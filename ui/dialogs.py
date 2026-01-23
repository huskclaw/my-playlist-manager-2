import os
from PyQt5 import QtWidgets
from core.database import load_songs_from_database, save_songs_to_database

class EditDialog(QtWidgets.QDialog):
    def __init__(self, songs, parent=None):
        super().__init__(parent)
        self.songs = songs
        self.hide_numbers = False
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Edit Song Details")
        layout = QtWidgets.QVBoxLayout(self)

        if len(self.songs) == 1:  # Single song mode
            # Filename group
            filename_group = QtWidgets.QGroupBox("File Name")
            filename_layout = QtWidgets.QVBoxLayout()
            
            # File name edit with preview label
            self.filename_preview = QtWidgets.QLabel()
            filename_layout.addWidget(self.filename_preview)
            
            self.filename_edit = QtWidgets.QLineEdit(os.path.basename(self.songs[0]["path"]))
            self.filename_edit.textChanged.connect(self.update_preview)
            filename_layout.addWidget(self.filename_edit)
            
            filename_group.setLayout(filename_layout)
            layout.addWidget(filename_group)
            
            # Initial preview update
            self.update_preview()

        # Series editing
        series_group = QtWidgets.QGroupBox("Series")
        series_layout = QtWidgets.QVBoxLayout()
        self.series_edit = QtWidgets.QLineEdit(self.songs[0]["series"])
        series_layout.addWidget(self.series_edit)
        
        # Add OK button for series
        if len(self.songs) > 1:
            series_button = QtWidgets.QPushButton("OK")
            series_button.clicked.connect(lambda: self.apply_single_edit("series"))
            series_layout.addWidget(series_button)
        
        series_group.setLayout(series_layout)
        layout.addWidget(series_group)

        # Weight editing
        weight_group = QtWidgets.QGroupBox("Weight")
        weight_layout = QtWidgets.QVBoxLayout()
        self.weight_spin = QtWidgets.QSpinBox()
        self.weight_spin.setRange(1, 4)  # Modified range to 1-4
        self.weight_spin.setValue(self.songs[0]["weight"])
        weight_layout.addWidget(self.weight_spin)
        
        # Add OK button for weight
        if len(self.songs) > 1:
            weight_button = QtWidgets.QPushButton("OK")
            weight_button.clicked.connect(lambda: self.apply_single_edit("weight"))
            weight_layout.addWidget(weight_button)
        
        weight_group.setLayout(weight_layout)
        layout.addWidget(weight_group)

        # Buttons - only show for single song edit
        if len(self.songs) == 1:
            button_box = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
            )
            button_box.accepted.connect(self.accept)
            button_box.rejected.connect(self.reject)
            layout.addWidget(button_box)

        if len(self.songs) > 1:
            msg = QtWidgets.QLabel(f"Editing {len(self.songs)} songs")
            msg.setStyleSheet("color: gray; font-style: italic;")
            layout.insertWidget(0, msg)
            
            # Add Cancel button at the bottom
            cancel_button = QtWidgets.QPushButton("Cancel")
            cancel_button.clicked.connect(self.reject)
            layout.addWidget(cancel_button)

    def apply_single_edit(self, field):
        """Apply edit for a single field (series or weight) across multiple songs"""
        all_songs = load_songs_from_database()
        
        try:
            for song in self.songs:
                db_song = next(s for s in all_songs if s["id"] == song["id"])
                if field == "series":
                    db_song["series"] = self.series_edit.text()
                elif field == "weight":
                    db_song["weight"] = self.weight_spin.value()
            
            save_songs_to_database(all_songs)
            if self.parent():
                self.parent().refresh_all_views()
                if hasattr(self.parent(), 'statusBar'):
                    self.parent().statusBar().showMessage(f"{field.capitalize()} updated successfully")
            
        except Exception as e:
            QtWidgets.QMessageBox.critical(
                self, "Error",
                f"An error occurred while updating {field}: {str(e)}"
            )

    def get_values(self):
        result = {
            "series": self.series_edit.text(),
            "weight": self.weight_spin.value()
        }
        if len(self.songs) == 1:
            result["filename"] = self.filename_edit.text()
        return result
    
    def update_preview(self):
        if len(self.songs) == 1:
            current_name = self.filename_edit.text()
            self.filename_preview.setText(f"Preview: {current_name}")

class OrderDialog(QtWidgets.QDialog):
    def __init__(self, max_order, parent=None):
        super().__init__(parent)
        self.max_order = max_order
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Set Order")
        layout = QtWidgets.QVBoxLayout(self)

        # Order input
        order_layout = QtWidgets.QHBoxLayout()
        self.order_spin = QtWidgets.QSpinBox()
        self.order_spin.setRange(1, self.max_order)
        order_layout.addWidget(QtWidgets.QLabel("New Order Position:"))
        order_layout.addWidget(self.order_spin)
        layout.addLayout(order_layout)

        # Buttons
        button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def get_order(self):
        return self.order_spin.value()

class OrderPreviewDialog(QtWidgets.QDialog):
    def __init__(self, current_order, max_order, parent=None):
        super().__init__(parent)
        self.current_order = current_order
        self.max_order = max_order
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("Order Preview")
        self.setMinimumWidth(800)
        layout = QtWidgets.QVBoxLayout(self)

        # Explanation label
        explain_label = QtWidgets.QLabel(
            "Preview the new order below. You can drag and drop rows to adjust the order."
        )
        layout.addWidget(explain_label)

        # Preview table
        self.table = QtWidgets.QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Order", "ID", "Name", "Path", "Series", "Weight"])
        self.table.setDragEnabled(True)
        self.table.setAcceptDrops(True)
        self.table.setDropIndicatorShown(True)
        self.table.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        layout.addWidget(self.table)

        # Populate table
        self.populate_table()

        # Action buttons layout
        button_layout = QtWidgets.QHBoxLayout()

        # Apply method group
        method_group = QtWidgets.QGroupBox("Apply Method")
        method_layout = QtWidgets.QVBoxLayout()
        
        self.current_dir_radio = QtWidgets.QRadioButton("Modify Current Directory")
        self.current_dir_radio.setChecked(True)
        self.new_dir_radio = QtWidgets.QRadioButton("Copy to New Directory")
        
        method_layout.addWidget(self.current_dir_radio)
        method_layout.addWidget(self.new_dir_radio)
        method_group.setLayout(method_layout)
        button_layout.addWidget(method_group)

        # Action buttons
        button_box = QtWidgets.QDialogButtonBox()
        self.apply_button = button_box.addButton("Apply", QtWidgets.QDialogButtonBox.ActionRole)
        self.cancel_button = button_box.addButton(QtWidgets.QDialogButtonBox.Cancel)
        
        self.apply_button.clicked.connect(self.accept)
        self.cancel_button.clicked.connect(self.reject)
        
        button_layout.addWidget(button_box)
        layout.addLayout(button_layout)

    def populate_table(self):
        self.table.setRowCount(len(self.current_order))
        for i, row_data in enumerate(self.current_order):
            for j, text in enumerate(row_data):
                item = QtWidgets.QTableWidgetItem(str(text))
                self.table.setItem(i, j, item)

    def get_apply_method(self):
        return "current" if self.current_dir_radio.isChecked() else "new"
