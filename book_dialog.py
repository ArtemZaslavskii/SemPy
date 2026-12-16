"""Диалог создания и редактирования книги."""
from pathlib import Path

from PyQt6 import uic
from PyQt6.QtWidgets import QDialog, QFileDialog, QMessageBox
from PyQt6.QtGui import QPixmap


class BookDialog(QDialog):
    """Форма книги, загружаемая из Qt Designer."""

    def __init__(self, ui_path, parent=None, book=None):
        super().__init__(parent)
        uic.loadUi(str(ui_path), self)
        self.book = book
        self.cover_path = ""
        self.coverLabel.setScaledContents(True)
        self.coverButton.clicked.connect(self.choose_cover)
        self.saveButton.clicked.connect(self.accept_if_valid)
        self.cancelButton.clicked.connect(self.reject)
        self.setWindowTitle("Редактирование книги" if book else "Новая книга")
        self.yearSpin.setRange(0, 2100)
        self.quantitySpin.setMinimum(1)
        if book:
            self.fill_form(book)

    def fill_form(self, book):
        self.titleEdit.setText(book["title"])
        self.authorEdit.setText(book["author"])
        self.genreEdit.setText(book["genre"])
        self.yearSpin.setValue(book["year"] or 0)
        self.isbnEdit.setText(book["isbn"])
        self.quantitySpin.setValue(book["quantity"])
        self.descriptionEdit.setPlainText(book["description"])
        self.cover_path = book["cover_path"]
        self.show_cover(self.cover_path)

    def choose_cover(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите обложку", "",
            "Изображения (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.cover_path = path
            self.show_cover(path)

    def show_cover(self, path):
        if path and Path(path).exists():
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                self.coverLabel.setPixmap(pixmap)
                return
        self.coverLabel.setText("Нет обложки")

    def accept_if_valid(self):
        if not self.titleEdit.text().strip():
            QMessageBox.warning(self, "Проверка", "Введите название книги.")
            self.titleEdit.setFocus()
            return
        if not self.authorEdit.text().strip():
            QMessageBox.warning(self, "Проверка", "Введите автора книги.")
            self.authorEdit.setFocus()
            return
        self.accept()

    def get_data(self):
        return {
            "title": self.titleEdit.text().strip(),
            "author": self.authorEdit.text().strip(),
            "genre": self.genreEdit.text().strip(),
            "year": self.yearSpin.value() or None,
            "isbn": self.isbnEdit.text().strip(),
            "quantity": self.quantitySpin.value(),
            "description": self.descriptionEdit.toPlainText().strip(),
            "cover_path": self.cover_path
        }
