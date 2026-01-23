import os
import random
import shutil
from collections import defaultdict
from PyQt5 import QtWidgets, QtGui, QtCore
from core.database import (
    load_folder_songs, load_songs_from_database, save_songs_to_database,
    get_playlist_order, update_playlist_order, load_playlists_from_database
)
from core.metadata import add_id_to_metadata, update_song_title_metadata
from core.constants import ORDER_PATTERN, ID_PREFIX

class OrderTab(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.current_changes = {}  # Store temporary order changes
        self.setup_ui()

    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)

        # Top controls
        controls_layout = QtWidgets.QHBoxLayout()
        
        # Change order controls
        order_layout = QtWidgets.QHBoxLayout()
        order_label = QtWidgets.QLabel("New Order:")
        self.order_spin = QtWidgets.QSpinBox()
        self.order_spin.setMinimum(1)
        self.set_order_button = QtWidgets.QPushButton("Set Order")
        self.set_order_button.clicked.connect(self.set_new_order)
        
        # Add Randomize button
        self.randomize_button = QtWidgets.QPushButton("Randomize")
        self.randomize_button.clicked.connect(self.randomize_songs)

        order_layout.addWidget(order_label)
        order_layout.addWidget(self.order_spin)
        order_layout.addWidget(self.set_order_button)
        order_layout.addWidget(self.randomize_button)  # Add randomize button to layout
        controls_layout.addLayout(order_layout)

        # Add enable and disable buttons
        enable_disable_layout = QtWidgets.QHBoxLayout()
        self.enable_button = QtWidgets.QPushButton("Enable Selected")
        self.enable_button.clicked.connect(self.enable_selected_songs)
        self.disable_button = QtWidgets.QPushButton("Disable Selected")
        self.disable_button.clicked.connect(self.disable_selected_songs)
        
        enable_disable_layout.addWidget(self.enable_button)
        enable_disable_layout.addWidget(self.disable_button)
        controls_layout.addLayout(enable_disable_layout)
        
        layout.addLayout(controls_layout)

        # Table for showing songs
        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(7)  # Added Preview Order column
        self.table.setHorizontalHeaderLabels([
            "Current Order", "Preview Order", "ID", "Name", "Path", "Series", "Weight"
        ])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        layout.addWidget(self.table)

        # Bottom controls for applying changes
        bottom_layout = QtWidgets.QHBoxLayout()
        
        # Method selection
        self.method_group = QtWidgets.QGroupBox("Apply Method")
        method_layout = QtWidgets.QHBoxLayout()
        self.current_dir_radio = QtWidgets.QRadioButton("Modify Current Directory")
        self.new_dir_radio = QtWidgets.QRadioButton("Copy to New Directory")
        self.current_dir_radio.setChecked(True)
        
        method_layout.addWidget(self.current_dir_radio)
        method_layout.addWidget(self.new_dir_radio)
        self.method_group.setLayout(method_layout)
        
        # Action buttons
        self.apply_button = QtWidgets.QPushButton("Apply Changes")
        self.apply_button.clicked.connect(self.apply_changes)
        self.reset_button = QtWidgets.QPushButton("Reset Changes")
        self.reset_button.clicked.connect(self.reset_changes)
        
        bottom_layout.addWidget(self.method_group)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.reset_button)
        bottom_layout.addWidget(self.apply_button)
        
        layout.addLayout(bottom_layout)

    def refresh_view(self):
        if not self.parent.current_folder:
            return

        self.table.setSortingEnabled(False)
        self.table.clearContents()
        
        # Get songs with their order information
        folder_songs = load_folder_songs(self.parent.current_folder)
        
        # Sort by order
        folder_songs.sort(key=lambda x: x.get("order", 0))
        
        # Update table
        self.table.setRowCount(len(folder_songs))
        self.order_spin.setMaximum(len(folder_songs))
        
        for row, song in enumerate(folder_songs):
            current_order = song.get("order", 0)
            preview_order = self.current_changes.get(song["id"], current_order)
            
            # Create items for all columns
            order_item = QtWidgets.QTableWidgetItem()
            order_item.setData(QtCore.Qt.DisplayRole, current_order)
            
            preview_item = QtWidgets.QTableWidgetItem()
            id_item = QtWidgets.QTableWidgetItem(song["id"])
            name_item = QtWidgets.QTableWidgetItem(song["name"])
            path_item = QtWidgets.QTableWidgetItem(song["path"])
            series_item = QtWidgets.QTableWidgetItem(song["series"])
            weight_item = QtWidgets.QTableWidgetItem(str(song["weight"]))
            
            # Set items in table
            self.table.setItem(row, 0, order_item)
            self.table.setItem(row, 1, preview_item)
            self.table.setItem(row, 2, id_item)
            self.table.setItem(row, 3, name_item)
            self.table.setItem(row, 4, path_item)
            self.table.setItem(row, 5, series_item)
            self.table.setItem(row, 6, weight_item)

            # Handle display and styling for preview order
            if preview_order == -1:  # Disabled status
                preview_item.setData(QtCore.Qt.DisplayRole, "Disabled")
                light_gray = QtGui.QColor(245, 245, 245)  # Light gray background
                for col in range(7):
                    self.table.item(row, col).setBackground(light_gray)
            else:
                preview_item.setData(QtCore.Qt.DisplayRole, preview_order)
                if preview_order != current_order:
                    light_yellow = QtGui.QColor(255, 255, 200)  # Light yellow background
                    preview_item.setBackground(light_yellow)

        self.table.setSortingEnabled(True)
        self.apply_button.setEnabled(bool(self.current_changes))
        self.reset_button.setEnabled(bool(self.current_changes))

    def set_new_order(self):
        selected_rows = sorted(set(item.row() for item in self.table.selectedItems()))
        if not selected_rows:
            return
            
        new_order = self.order_spin.value()
        folder_songs = load_folder_songs(self.parent.current_folder)
        total_songs = len(folder_songs)
        
        # Get selected song IDs
        selected_song_ids = [self.table.item(row, 2).text() for row in selected_rows]
        
        # First, preserve currently disabled songs
        disabled_songs = {
            song_id: order for song_id, order in self.current_changes.items()
            if order == -1
        }
        
        # Create a mapping of current orders (considering both actual and preview orders)
        current_order_mapping = {}
        for song in folder_songs:
            song_id = song["id"]
            if song_id in disabled_songs:
                continue
            current_order_mapping[song_id] = self.current_changes.get(song_id, song.get("order", 0))
        
        # Clear previous changes (except disabled songs)
        self.current_changes.clear()
        self.current_changes.update(disabled_songs)
        
        # Calculate how many positions we need to shift
        positions_needed = len(selected_song_ids)
        
        # Sort songs by their current order for processing
        sorted_songs = sorted(
            [(song_id, order) for song_id, order in current_order_mapping.items()],
            key=lambda x: x[1]
        )
        
        # Create new order assignments
        new_orders = {}
        current_pos = 1
        
        # Process all songs in order
        for song_id, _ in sorted_songs:
            if song_id in selected_song_ids:
                continue
            
            # Skip the range where selected songs will be placed
            if current_pos == new_order:
                current_pos += positions_needed
                
            if current_pos <= total_songs:
                new_orders[song_id] = current_pos
                current_pos += 1
        
        # Place selected songs in their new positions
        for i, song_id in enumerate(selected_song_ids):
            new_orders[song_id] = new_order + i
        
        # Update current_changes with new orders
        self.current_changes.update(new_orders)
        
        self.refresh_view()

    def randomize_songs(self):
        """Handle the randomization of songs in the current folder"""
        if not self.parent.current_folder:
            return

        # Get current folder songs
        folder_songs = load_folder_songs(self.parent.current_folder)
        
        # Filter out disabled songs (those with order -1)
        active_songs = [
            song for song in folder_songs
            if self.current_changes.get(song['id'], song.get('order', 0)) != -1
        ]

        if not active_songs:
            return

        # Randomize the playlist
        randomized_songs = self.randomize_playlist(active_songs)

        # Update the current_changes dictionary with new orders
        for new_order, song in enumerate(randomized_songs, start=1):
            self.current_changes[song['id']] = new_order

        # Refresh the view to show the new ordering
        self.refresh_view()

    def randomize_playlist(self, songs):
        """
        Randomizes a playlist while maintaining even distribution of series,
        balancing between large and small series throughout the playlist.
        Includes weight-based distribution for songs within each band's pile.

        :param songs: List of dictionaries, each with 'series', 'weight', and other metadata
        :return: List of shuffled songs
        """
        
        # Group songs by series and get series sizes
        series_dict = defaultdict(list)
        for song in songs:
            series_dict[song['series']].append(song)

        # Calculate target distribution for each series
        total_songs = len(songs)
        distribution_points = {}
        for series, series_songs in series_dict.items():
            # Calculate roughly how many slots we want between each song
            series_size = len(series_songs)
            distribution_points[series] = [
                int((i * total_songs) / series_size) 
                for i in range(series_size)
            ]
            # Add some randomness to the distribution points while maintaining order
            for i in range(len(distribution_points[series])):
                shift = random.randint(-2, 2)  # Small random shift
                distribution_points[series][i] = max(0, min(
                    total_songs - 1,
                    distribution_points[series][i] + shift
                ))

        # Shuffle songs within each series with weight-based distribution
        for series, series_songs in series_dict.items():
            # Group songs by weight
            weight_buckets = defaultdict(list)
            for song in series_songs:
                weight_buckets[song['weight']].append(song)

            # Sort weights by descending importance (4 -> 1)
            sorted_weights = sorted(weight_buckets.keys(), reverse=True)

            # Distribute songs from each weight bucket into the shuffled list
            shuffled_songs = []
            while any(weight_buckets.values()):
                for weight in sorted_weights:
                    if weight_buckets[weight]:
                        shuffled_songs.append(weight_buckets[weight].pop(0))

            # Assign back to series_songs with weight evenly distributed
            series_dict[series] = shuffled_songs

        # Initialize result list and tracking variables
        result = [None] * total_songs  # Pre-allocate list with None
        used_positions = set()
        series_index = {series: 0 for series in series_dict.keys()}

        # First pass: Place songs near their target positions
        for series in series_dict.keys():
            songs_to_place = series_dict[series]
            target_points = distribution_points[series]

            for i, target in enumerate(target_points):
                if i >= len(songs_to_place):
                    break

                # Look for the closest available position to the target
                search_radius = 0
                while search_radius < total_songs:
                    for offset in [0, 1, -1]:  # Try target, then adjacent positions
                        pos = target + (offset * search_radius)
                        if 0 <= pos < total_songs and pos not in used_positions:
                            # Check if adjacent positions don't have same series
                            adjacent_clear = True
                            for adj in [pos-1, pos+1]:
                                if (0 <= adj < total_songs and 
                                    result[adj] is not None and 
                                    result[adj]['series'] == songs_to_place[i]['series']):
                                    adjacent_clear = False
                                    break

                            if adjacent_clear:
                                result[pos] = songs_to_place[i]
                                used_positions.add(pos)
                                break
                    if pos in used_positions:  # If we placed a song, break the radius loop
                        break
                    search_radius += 1

        # Second pass: Fill any remaining gaps
        remaining_songs = []
        for series, songs in series_dict.items():
            remaining_songs.extend(
                song for song in songs 
                if song not in result
            )

        # Shuffle remaining songs
        random.shuffle(remaining_songs)

        # Fill gaps
        for i in range(total_songs):
            if result[i] is None and remaining_songs:
                # Find a remaining song that doesn't create adjacent series
                for j, song in enumerate(remaining_songs):
                    adjacent_clear = True
                    for adj in [i-1, i+1]:
                        if (0 <= adj < total_songs and 
                            result[adj] is not None and 
                            result[adj]['series'] == song['series']):
                            adjacent_clear = False
                            break

                    if adjacent_clear:
                        result[i] = song
                        remaining_songs.pop(j)
                        break

        # Final pass: If any positions are still None, fill them with any remaining songs
        for i in range(total_songs):
            if result[i] is None and remaining_songs:
                result[i] = remaining_songs.pop(0)

        return [song for song in result if song is not None]

    def enable_selected_songs(self):
        """Enable selected songs and assign them new order numbers at the end"""
        selected_rows = sorted(set(item.row() for item in self.table.selectedItems()))
        if not selected_rows:
            return
        
        # Get selected song IDs and their current preview orders
        selected_songs = [
            (self.table.item(row, 2).text(),  # ID
            self.current_changes.get(
                self.table.item(row, 2).text(),  # Get preview order
                int(self.table.item(row, 0).text())  # Fallback to current order
            ))
            for row in selected_rows
        ]
        
        # Filter out songs that are not disabled (preview order != -1)
        disabled_songs = [(song_id, order) for song_id, order in selected_songs if order == -1]
        if not disabled_songs:
            return  # Exit if no disabled songs were selected
        
        # Find the highest current order number (excluding disabled songs)
        folder_songs = load_folder_songs(self.parent.current_folder)
        current_orders = []
        for song in folder_songs:
            preview_order = self.current_changes.get(song["id"], song.get("order", 0))
            if preview_order != -1:  # Only consider enabled songs
                current_orders.append(preview_order)
        
        next_order = max(current_orders, default=0) + 1
        
        # Enable only the disabled songs and assign them consecutive order numbers
        for song_id, _ in disabled_songs:
            self.current_changes[song_id] = next_order
            next_order += 1
        
        self.refresh_view()
    
    def disable_selected_songs(self):
        selected_rows = sorted(set(item.row() for item in self.table.selectedItems()))
        if not selected_rows:
            return
        
        # Get selected song IDs and their current orders
        selected_songs = [(self.table.item(row, 2).text(),  # ID
                          int(self.table.item(row, 0).text()))  # Current order
                         for row in selected_rows]
        
        # Mark selected songs as disabled in preview
        for song_id, _ in selected_songs:
            self.current_changes[song_id] = -1
        
        # Reorder remaining songs
        folder_songs = load_folder_songs(self.parent.current_folder)
        current_pos = 1
        
        for song in folder_songs:
            if song["id"] not in [s[0] for s in selected_songs]:
                if current_pos != song.get("order", 0):  # Only update if order changes
                    self.current_changes[song["id"]] = current_pos
                current_pos += 1
        
        self.refresh_view()

    def reset_changes(self):
        self.current_changes.clear()
        self.refresh_view()

    def apply_changes(self):
        if not self.current_changes:
            return

        try:
            current_dir = self.parent.current_folder
            target_dir = current_dir
            disabled_folder = os.path.join(current_dir, "Disabled")
            
            if self.new_dir_radio.isChecked():
                target_dir = QtWidgets.QFileDialog.getExistingDirectory(
                    self, "Select New Directory", current_dir
                )
                if not target_dir:
                    return
                os.makedirs(target_dir, exist_ok=True)
            else:
                os.makedirs(disabled_folder, exist_ok=True)

            # Load current state
            songs = load_songs_from_database()
            new_songs = []
            used_ids = {s["id"] for s in songs}
            
            # Track all changes for potential rollback
            file_operations = []  # List of (operation, old_path, new_path) tuples
            db_changes = []  # List of (song_dict, original_state) tuples
            new_db_entries = []  # List of new songs to be added
            
            # First pass: Validate all file operations are possible
            for song in songs:
                if os.path.dirname(song["path"]) == current_dir:
                    old_path = song["path"]
                    filename = os.path.basename(old_path)
                    
                    # Skip if file doesn't exist
                    if not os.path.exists(old_path):
                        raise FileNotFoundError(f"Source file not found: {old_path}")
                    
                    # Extract original filename without order prefix
                    match = ORDER_PATTERN.match(filename)
                    original_name = match.group(2) if match else filename
                    
                    # Get the new order
                    current_order = get_playlist_order(current_dir, song["id"])
                    new_order = self.current_changes.get(song["id"], current_order)
                    
                    # Check if the song is disabled
                    is_disabled = new_order == -1 or (
                        song["id"] not in self.current_changes and 
                        current_order == -1
                    )
                    
                    if is_disabled and not self.new_dir_radio.isChecked():
                        new_path = os.path.join(disabled_folder, filename)
                        # Check if target path is writable
                        if os.path.exists(new_path):
                            try:
                                with open(new_path, 'ab'):
                                    pass
                            except IOError:
                                raise IOError(f"Cannot write to target path: {new_path}")
                        file_operations.append(('move', old_path, new_path))
                        song["path"] = new_path  # Update path in song dict
                        db_changes.append((song, song.copy()))
                    elif not is_disabled:  # Only process enabled songs
                        new_filename = f"{new_order:03d} {original_name}"
                        
                        if self.new_dir_radio.isChecked():
                            new_path = os.path.join(target_dir, new_filename)
                            # Check if target path is writable
                            if os.path.exists(new_path):
                                try:
                                    with open(new_path, 'ab'):
                                        pass
                                except IOError:
                                    raise IOError(f"Cannot write to target path: {new_path}")
                            
                            file_operations.append(('copy', old_path, new_path))
                            
                            # Generate new unique ID for this song
                            new_id = None
                            for i in range(10000):
                                candidate_id = f"{ID_PREFIX}{i:04d}"
                                if candidate_id not in used_ids:
                                    new_id = candidate_id
                                    used_ids.add(new_id)
                                    break
                            
                            if new_id is None:
                                raise ValueError("No available IDs left.")
                            
                            new_song = {
                                "id": new_id,
                                "name": new_filename,
                                "path": new_path,
                                "series": song["series"],
                                "weight": song["weight"]
                            }
                            new_db_entries.append((new_song, new_order))
                        else:
                            new_path = os.path.join(current_dir, new_filename)
                            # Check if target path is writable
                            if os.path.exists(new_path):
                                try:
                                    with open(new_path, 'ab'):
                                        pass
                                except IOError:
                                    raise IOError(f"Cannot write to target path: {new_path}")
                            
                            file_operations.append(('rename', old_path, new_path))
                            song["path"] = new_path  # Update path in song dict
                            song["name"] = new_filename  # Update name in song dict
                            db_changes.append((song, song.copy()))
            
            # Second pass: Execute all operations
            try:
                # Execute file operations
                for operation, old_path, new_path in file_operations:
                    if operation == 'move':
                        shutil.move(old_path, new_path)
                    elif operation == 'copy':
                        shutil.copy2(old_path, new_path)
                    elif operation == 'rename':
                        os.rename(old_path, new_path)
                
                # Update database entries and metadata
                for song, original in db_changes:
                    if os.path.exists(song["path"]):  # Only update if file operation succeeded
                        # Update metadata
                        update_song_title_metadata(song["path"], os.path.splitext(os.path.basename(song["path"]))[0])
                        
                        # Update order in database
                        if not self.new_dir_radio.isChecked():
                            new_order = self.current_changes.get(song["id"], get_playlist_order(current_dir, song["id"]))
                            update_playlist_order(current_dir, song["id"], new_order)
                            
                            # Find and update the song in the main songs list
                            for s in songs:
                                if s["id"] == song["id"]:
                                    s["path"] = song["path"]
                                    s["name"] = song["name"]
                                    break
                
                # Add new songs and update their metadata
                for new_song, new_order in new_db_entries:
                    add_id_to_metadata(new_song["path"], new_song["id"])
                    update_song_title_metadata(new_song["path"], os.path.splitext(os.path.basename(new_song["path"]))[0])
                    
                    # Update order for the new song
                    update_playlist_order(target_dir, new_song["id"], new_order)
                    new_songs.append(new_song)
                
                # Update database
                if new_songs:
                    songs.extend(new_songs)
                save_songs_to_database(songs)
                
            except Exception as e:
                # Rollback file operations
                for operation, old_path, new_path in reversed(file_operations):
                    try:
                        if operation == 'move' or operation == 'rename':
                            if os.path.exists(new_path) and not os.path.exists(old_path):
                                os.rename(new_path, old_path)
                        elif operation == 'copy':
                            if os.path.exists(new_path):
                                os.remove(new_path)
                    except:
                        pass  # Best effort rollback
                
                # Restore database to original state
                original_songs = [original for _, original in db_changes]
                save_songs_to_database(original_songs)
                
                raise Exception(f"Operation failed, changes rolled back: {str(e)}")
            
            # If new directory was created, switch to it
            if self.new_dir_radio.isChecked():
                self.parent.current_folder = target_dir
                self.parent.folder_path.setText(target_dir)
            
            # Reset changes and refresh views
            self.current_changes.clear()
            self.parent.refresh_all_views()
            if hasattr(self.parent, 'statusBar'):
                self.parent.statusBar().showMessage("Order changes applied successfully")
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self, "Error",
                f"An error occurred while applying changes: {str(e)}"
            )
            self.parent.refresh_all_views()
