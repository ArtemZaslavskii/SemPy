"""Точка входа приложения «Библиотека»."""
import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon

from database import LibraryDatabase
from main_window import MainWindow


def main():
    """Создаёт приложение, подключает БД и запускает главное окно."""
    app = QApplication(sys.argv)
    app.setApplicationName("Библиотека")
    app.setOrganizationName("Student Project")
    app.setStyle("Fusion")

    project_dir = Path(__file__).resolve().parent
    database_path = project_dir / "library.db"
    db = LibraryDatabase(database_path)

    window = MainWindow(db, project_dir)
    window.show()
    exit_code = app.exec()
    db.close()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
