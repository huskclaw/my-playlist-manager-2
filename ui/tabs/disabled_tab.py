import os
import shutil
from PyQt5 import QtWidgets
from core.database import (
    load_songs_from_database, save_songs_to_database,
    get_playlist_order, update_playlist_order, load_playlists_from_database
)

class DisabledTab(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent = parent
        self.setup_ui()

    def setup_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        
        # Table for showing disabled songs
        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "ID", "Name", "Path", "Series", "Weight", "Original Order"
        ])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        layout.addWidget(self.table)
        
        # Enable button
        self.enable_button = QtWidgets.QPushButton("Enable Selected")
        self.enable_button.clicked.connect(self.enable_selected_songs)
        layout.addWidget(self.enable_button)

    def refresh_view(self):
        if not self.parent.current_folder:
            return
            
        disabled_folder = os.path.join(self.parent.current_folder, "Disabled")
        if not os.path.exists(disabled_folder):
            self.table.setRowCount(0)
            return
            
        # Get disabled songs
        songs = load_songs_from_database()
        disabled_songs = [
            song for song in songs 
            if os.path.dirname(song["path"]) == disabled_folder
        ]
        
        self.table.setRowCount(len(disabled_songs))
        for row, song in enumerate(disabled_songs):
            self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(song["id"]))
            self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(song["name"]))
            self.table.setItem(row, 2, QtWidgets.QTableWidgetItem(song["path"]))
            self.table.setItem(row, 3, QtWidgets.QTableWidgetItem(song["series"]))
            self.table.setItem(row, 4, QtWidgets.QTableWidgetItem(str(song["weight"])))
            
            # Get original order if available
            original_order = get_playlist_order(disabled_folder, song["id"])
            self.table.setItem(row, 5, QtWidgets.QTableWidgetItem(str(original_order)))

    def enable_selected_songs(self):
        selected_rows = sorted(set(item.row() for item in self.table.selectedItems()))
        if not selected_rows:
            return
            
        try:
            songs = load_songs_from_database()
            current_dir = self.parent.current_folder
            disabled_folder = os.path.join(current_dir, "Disabled")
            
            # Get current max order from active (non-disabled) songs
            current_max_order = 0
            playlists = load_playlists_from_database()
            playlist_entry = next(
                (p for p in playlists if p["folder_path"] == current_dir),
                None
            )
            if playlist_entry:
                # Only consider orders of songs that are not in the Disabled folder
                active_song_ids = {s["id"] for s in songs 
                                if os.path.dirname(s["path"]) == current_dir}
                current_max_order = max(
                    (o["order"] for o in playlist_entry["orders"]
                    if o["id"] in active_song_ids),
                    default=0
                )
            
            # Process each selected song
            for row in selected_rows:
                song_id = self.table.item(row, 0).text()
                song = next((s for s in songs if s["id"] == song_id), None)
                
                if song:
                    # Move file back to main folder
                    old_path = song["path"]
                    filename = os.path.basename(old_path)
                    new_path = os.path.join(current_dir, filename)
                    
                    # Use shutil.move and handle file removal
                    if os.path.exists(old_path):
                        shutil.move(old_path, new_path)
                        # If original file still exists after move, delete it
                        if os.path.exists(old_path):
                            os.remove(old_path)
                    
                    song["path"] = new_path
                    
                    # Assign new order (next number after current max)
                    current_max_order += 1
                    update_playlist_order(current_dir, song_id, current_max_order)
            
            save_songs_to_database(songs)
            self.parent.refresh_all_views()
            if hasattr(self.parent, 'statusBar'):
                self.parent.statusBar().showMessage("Selected songs enabled successfully")
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self, "Error",
                f"An error occurred while enabling songs: {str(e)}"
            )
            self.parent.refresh_all_views()
