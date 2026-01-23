from PyQt5 import QtWidgets
from core.database import initialize_database
from ui.main_window import PlaylistManagerUI

def main():
    initialize_database()
    app = QtWidgets.QApplication([])
    window = PlaylistManagerUI()
    window.show()
    app.exec_()

if __name__ == "__main__":
    main()
