import os
from PyQt5 import QtWidgets, QtCore
from core.database import (
    load_folder_songs, load_songs_from_database, save_songs_to_database,
    get_playlist_order, add_song_to_database, remove_song_from_database,
    load_playlists_from_database, save_playlists_to_database
)
from core.metadata import get_id_from_metadata, update_song_title_metadata
from core.constants import ORDER_PATTERN
from ui.dialogs import EditDialog
from ui.tabs.order_tab import OrderTab
from ui.tabs.disabled_tab import DisabledTab
from mutagen.id3 import ID3

class PlaylistManagerUI(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Playlist Manager")
        self.setGeometry(100, 100, 1000, 700)
        self.current_folder = None
        self.hide_numbers = False
        
        # Create main widget and layout
        main_widget = QtWidgets.QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QtWidgets.QVBoxLayout(main_widget)
        
        # Create folder selection at the top
        folder_layout = QtWidgets.QHBoxLayout()
        self.folder_label = QtWidgets.QLabel("Current Folder:")
        self.folder_path = QtWidgets.QLineEdit()
        self.folder_path.setReadOnly(True)
        self.browse_button = QtWidgets.QPushButton("Browse")
        self.browse_button.clicked.connect(self.browse_folder)
        # Add refresh button
        self.refresh_button = QtWidgets.QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh_all_views)
        # Add delete playlist button
        self.delete_button = QtWidgets.QPushButton("Delete Playlist")
        self.delete_button.clicked.connect(self.delete_playlist)
        self.delete_button.setStyleSheet("QPushButton { color: red; }")
        
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(self.folder_path)
        folder_layout.addWidget(self.browse_button)
        folder_layout.addWidget(self.refresh_button)
        folder_layout.addWidget(self.delete_button)
        main_layout.addLayout(folder_layout)
        
        # Tabs
        self.tabs = QtWidgets.QTabWidget()
        main_layout.addWidget(self.tabs)
        
        self.tab_registered = QtWidgets.QWidget()
        self.tab_unregistered = QtWidgets.QWidget()
        self.tab_order = OrderTab(self)
        self.tab_disabled = DisabledTab(self)
        
        self.tabs.addTab(self.tab_registered, "Registered Songs")
        self.tabs.addTab(self.tab_unregistered, "Unregistered Songs")
        self.tabs.addTab(self.tab_order, "Order Management")
        self.tabs.addTab(self.tab_disabled, "Disabled Songs")
        
        # Setup tabs
        self.setup_registered_tab()
        self.setup_unregistered_tab()
        
        # Status bar
        self.statusBar().showMessage("Ready")

    def setup_registered_tab(self):
        layout = QtWidgets.QVBoxLayout()
        
        # Add filter controls
        filter_layout = QtWidgets.QHBoxLayout()
        self.filter_input = QtWidgets.QLineEdit()
        self.filter_input.setPlaceholderText("Search songs...")
        self.filter_input.textChanged.connect(self.filter_registered_songs)
        filter_layout.addWidget(self.filter_input)
        
        layout.addLayout(filter_layout)
        
        # Setup table with modified column behavior
        self.table_registered = QtWidgets.QTableWidget()
        self.table_registered.setColumnCount(6)
        self.table_registered.setHorizontalHeaderLabels(["Order", "ID", "Name", "Path", "Series", "Weight"])
        
        # Set individual column resize modes and default widths
        self.table_registered.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Interactive)
        self.table_registered.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Interactive)
        self.table_registered.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.Interactive)
        self.table_registered.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Interactive)
        self.table_registered.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.Interactive)
        self.table_registered.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.Interactive)
        
        # Set default column widths
        self.table_registered.setColumnWidth(0, 60)   # Order
        self.table_registered.setColumnWidth(1, 80)   # ID
        self.table_registered.setColumnWidth(2, 300)  # Name
        self.table_registered.setColumnWidth(3, 300)  # Path
        self.table_registered.setColumnWidth(4, 150)  # Series
        self.table_registered.setColumnWidth(5, 60)   # Weight
        
        self.table_registered.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table_registered.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.table_registered.setSortingEnabled(True)
        
        # Connect sorting signal
        self.table_registered.horizontalHeader().sortIndicatorChanged.connect(self.on_sort_changed)
        layout.addWidget(self.table_registered)
        
        button_layout = QtWidgets.QHBoxLayout()
        self.edit_button = QtWidgets.QPushButton("Edit Selected")
        self.edit_button.clicked.connect(self.edit_selected_songs)
        self.remove_button = QtWidgets.QPushButton("Remove Selected")
        self.remove_button.clicked.connect(self.remove_selected_songs)
        
        button_layout.addWidget(self.edit_button)
        button_layout.addWidget(self.remove_button)
        layout.addLayout(button_layout)
        
        self.tab_registered.setLayout(layout)

        # Add toggle button for number display in main view
        self.main_toggle_button = QtWidgets.QPushButton("Toggle Number Display")
        self.main_toggle_button.setCheckable(True)
        self.main_toggle_button.clicked.connect(self.toggle_main_number_display)
        filter_layout.addWidget(self.main_toggle_button)

    def toggle_main_number_display(self):
        self.hide_numbers = self.main_toggle_button.isChecked()
        self.refresh_all_views()

    def setup_unregistered_tab(self):
        layout = QtWidgets.QVBoxLayout()
        
        # List widget with extended selection mode
        self.list_unregistered = QtWidgets.QListWidget()
        self.list_unregistered.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        layout.addWidget(self.list_unregistered)
        
        # Add buttons
        button_layout = QtWidgets.QHBoxLayout()
        self.button_add = QtWidgets.QPushButton("Add Selected")
        self.button_add.clicked.connect(self.add_selected_songs)
        self.button_select_all = QtWidgets.QPushButton("Select All")
        self.button_select_all.clicked.connect(self.list_unregistered.selectAll)
        
        button_layout.addWidget(self.button_select_all)
        button_layout.addWidget(self.button_add)
        layout.addLayout(button_layout)
        
        self.tab_unregistered.setLayout(layout)

    def browse_folder(self):
        folder_path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder_path:
            self.current_folder = folder_path
            self.folder_path.setText(folder_path)
            self.refresh_all_views()
            self.statusBar().showMessage(f"Loaded folder: {folder_path}")

    def refresh_all_views(self):
        self.load_registered_songs()
        self.load_unregistered_songs()
        self.tab_order.refresh_view()
        self.tab_disabled.refresh_view()

    def on_sort_changed(self, logical_index, order):
        """Handle sorting of columns"""
        self.load_registered_songs()

    def load_registered_songs(self):
        if not self.current_folder:
            return

        current_scroll = self.table_registered.verticalScrollBar().value()
        search_text = self.filter_input.text().lower()

        # Temporarily disable sorting to prevent recursion
        self.table_registered.setSortingEnabled(False)

        # Clear the table
        self.table_registered.setRowCount(0)

        # Load songs with their order information
        folder_songs = load_folder_songs(self.current_folder)

        # Apply search filter if search text exists
        if search_text:
            folder_songs = [
                song for song in folder_songs
                if search_text in song["name"].lower() or
                search_text in song["series"].lower() or
                search_text in song["id"].lower()
            ]

        # Get current sort column and order
        header = self.table_registered.horizontalHeader()
        sort_column = header.sortIndicatorSection()
        sort_order = header.sortIndicatorOrder()

        # Sort the songs list based on the current sort column
        if sort_column == 0:  # Order
            folder_songs.sort(key=lambda x: x.get("order", 0), reverse=(sort_order == QtCore.Qt.DescendingOrder))
        elif sort_column == 1:  # ID
            folder_songs.sort(key=lambda x: x["id"], reverse=(sort_order == QtCore.Qt.DescendingOrder))
        elif sort_column == 2:  # Name
            folder_songs.sort(key=lambda x: x["name"], reverse=(sort_order == QtCore.Qt.DescendingOrder))
        elif sort_column == 3:  # Path
            folder_songs.sort(key=lambda x: x["path"], reverse=(sort_order == QtCore.Qt.DescendingOrder))
        elif sort_column == 4:  # Series
            folder_songs.sort(key=lambda x: x["series"], reverse=(sort_order == QtCore.Qt.DescendingOrder))
        elif sort_column == 5:  # Weight
            folder_songs.sort(key=lambda x: x["weight"], reverse=(sort_order == QtCore.Qt.DescendingOrder))

        # Populate the table
        for row, song in enumerate(folder_songs):
            self.table_registered.insertRow(row)

            # Create and set items
            order_item = QtWidgets.QTableWidgetItem()
            order_item.setData(QtCore.Qt.DisplayRole, int(song.get("order", 0)))

            id_item = QtWidgets.QTableWidgetItem(song["id"])
            
            # Apply name display logic
            display_name = song["name"]
            if self.hide_numbers:
                match = ORDER_PATTERN.match(display_name)
                if match:
                    display_name = match.group(2)
            name_item = QtWidgets.QTableWidgetItem(display_name)
            
            path_item = QtWidgets.QTableWidgetItem(song["path"])
            series_item = QtWidgets.QTableWidgetItem(song["series"])

            weight_item = QtWidgets.QTableWidgetItem()
            weight_item.setData(QtCore.Qt.DisplayRole, int(song["weight"]))

            # Set items
            self.table_registered.setItem(row, 0, order_item)
            self.table_registered.setItem(row, 1, id_item)
            self.table_registered.setItem(row, 2, name_item)
            self.table_registered.setItem(row, 3, path_item)
            self.table_registered.setItem(row, 4, series_item)
            self.table_registered.setItem(row, 5, weight_item)

        # Re-enable sorting
        self.table_registered.setSortingEnabled(True)

        # Restore scroll position
        self.table_registered.verticalScrollBar().setValue(current_scroll)

    def load_unregistered_songs(self):
        if not self.current_folder:
            return
            
        self.list_unregistered.clear()
        registered_paths = {song["path"] for song in load_songs_from_database()}
        
        if os.path.exists(self.current_folder):
            for filename in os.listdir(self.current_folder):
                if filename.lower().endswith('.mp3'):
                    file_path = os.path.join(self.current_folder, filename)
                    if file_path not in registered_paths:
                        self.list_unregistered.addItem(filename)

    def filter_registered_songs(self):
        self.load_registered_songs()

    def edit_selected_songs(self):
        selected_rows = sorted(set(item.row() for item in self.table_registered.selectedItems()))
        if not selected_rows:
            return

        # Get selected songs data
        songs_to_edit = []
        for row in selected_rows:
            song_id = self.table_registered.item(row, 1).text()
            songs = load_songs_from_database()
            song = next((s for s in songs if s["id"] == song_id), None)
            if song:
                # Add order information
                song["order"] = get_playlist_order(self.current_folder, song_id)
                songs_to_edit.append(song)

        if not songs_to_edit:
            return

        dialog = EditDialog(songs_to_edit, self)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            values = dialog.get_values()
            self.apply_edits(songs_to_edit, values)

    def apply_edits(self, songs_to_edit, values):
        all_songs = load_songs_from_database()
        
        try:
            for song in songs_to_edit:
                db_song = next(s for s in all_songs if s["id"] == song["id"])
                db_song["series"] = values["series"]
                db_song["weight"] = values["weight"]

                if len(songs_to_edit) == 1 and "filename" in values:
                    old_path = song["path"]
                    new_filename = values["filename"]
                    new_path = os.path.join(os.path.dirname(old_path), new_filename)

                    if new_filename != os.path.basename(old_path):
                        os.rename(old_path, new_path)
                        db_song["path"] = new_path
                        db_song["name"] = new_filename

                        # Update title metadata
                        update_song_title_metadata(new_path, os.path.splitext(new_filename)[0])

            save_songs_to_database(all_songs)
            self.refresh_all_views()
            self.statusBar().showMessage("Changes applied successfully")

        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self, "Error",
                f"An error occurred while applying changes: {str(e)}"
            )
            self.refresh_all_views()

    def remove_selected_songs(self):
        selected_rows = sorted(set(item.row() for item in self.table_registered.selectedItems()), reverse=True)
        if not selected_rows:
            return
            
        reply = QtWidgets.QMessageBox.question(
            self, 'Confirm Removal',
            'Are you sure you want to remove the selected songs?',
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No
        )
        
        if reply == QtWidgets.QMessageBox.Yes:
            for row in selected_rows:
                song_id = self.table_registered.item(row, 1).text()
                file_path = self.table_registered.item(row, 3).text()
                
                try:
                    # Remove COMM tags from the file
                    audio = ID3(file_path)
                    audio.delall("COMM")
                    audio.save()
                except Exception as e:
                    print(f"Error removing metadata from {file_path}: {str(e)}")
                
                # Remove from both databases
                remove_song_from_database(song_id, self.current_folder)

            self.refresh_all_views()
            self.statusBar().showMessage("Selected songs removed successfully")

    def add_selected_songs(self):
        selected_items = self.list_unregistered.selectedItems()
        if not selected_items:
            return
            
        successful_adds = 0
        for item in selected_items:
            file_path = os.path.join(self.current_folder, item.text())
            
            # First check if the file has an ID in its metadata
            existing_id = get_id_from_metadata(file_path)
            if existing_id:
                # Check if this ID exists in our database
                songs = load_songs_from_database()
                existing_song = next((song for song in songs if song["id"] == existing_id), None)
                if existing_song:
                    # Update the existing entry if needed
                    existing_song["path"] = file_path
                    existing_song["name"] = os.path.basename(file_path)
                    save_songs_to_database(songs)
                    successful_adds += 1
                    continue
            
            # If no existing ID or invalid ID, create new entry
            if add_song_to_database(file_path):
                successful_adds += 1
        
        self.refresh_all_views()
        self.statusBar().showMessage(f"Added {successful_adds} songs successfully")

    def delete_playlist(self):
        """Delete the current playlist folder and its associated data"""
        if not self.current_folder:
            self.statusBar().showMessage("No folder selected")
            return
            
        # Show confirmation dialog
        reply = QtWidgets.QMessageBox.warning(
            self,
            'Delete Playlist',
            f'Are you sure you want to delete this playlist?\n\n'
            f'This will permanently delete:\n'
            f'- All files in {self.current_folder}\n'
            f'- Associated data in songs.json and playlists.json\n\n'
            'This action cannot be undone!',
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No
        )
        
        if reply == QtWidgets.QMessageBox.Yes:
            try:
                # Delete all files in the folder
                if os.path.exists(self.current_folder):
                    for root, dirs, files in os.walk(self.current_folder, topdown=False):
                        for name in files:
                            os.remove(os.path.join(root, name))
                        for name in dirs:
                            os.rmdir(os.path.join(root, name))
                    os.rmdir(self.current_folder)
                
                # Remove songs from songs.json
                songs = load_songs_from_database()
                songs = [song for song in songs 
                        if not song["path"].startswith(self.current_folder)]
                save_songs_to_database(songs)
                
                # Remove playlist from playlists.json
                playlists = load_playlists_from_database()
                playlists = [playlist for playlist in playlists 
                           if playlist["folder_path"] != self.current_folder]
                save_playlists_to_database(playlists)
                
                # Clear current folder and refresh UI
                self.current_folder = None
                self.folder_path.clear()
                self.refresh_all_views()
                self.statusBar().showMessage("Playlist deleted successfully")
                
            except Exception as e:
                QtWidgets.QMessageBox.critical(
                    self,
                    "Error",
                    f"An error occurred while deleting the playlist: {str(e)}"
                )
                self.refresh_all_views()
