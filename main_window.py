"""Главное окно: каталог, выдачи, статистика и экспорт."""
import csv
from pathlib import Path

from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QKeySequence, QPixmap
from PyQt6.QtWidgets import (
    QMainWindow, QMessageBox, QFileDialog, QTableWidgetItem,
    QMenu, QInputDialog, QDialog, QVBoxLayout, QLabel, QComboBox,
    QDialogButtonBox
)

from book_dialog import BookDialog


class MainWindow(QMainWindow):
    """Координирует интерфейс и вызывает методы слоя базы данных."""

    def __init__(self, database, project_dir):
        super().__init__()
        self.db = database
        self.project_dir = Path(project_dir)
        uic.loadUi(str(self.project_dir / "ui" / "main_window.ui"), self)
        self.selected_book_id = None
        self.configure_interface()
        self.connect_signals()
        self.create_actions()
        self.refresh_all()

    def configure_interface(self):
        self.booksTable.setColumnCount(7)
        self.booksTable.setHorizontalHeaderLabels([
            "ID", "Название", "Автор", "Жанр", "Год", "Всего", "Доступно"
        ])
        self.booksTable.setColumnHidden(0, True)
        self.booksTable.setSelectionBehavior(
            self.booksTable.SelectionBehavior.SelectRows
        )
        self.booksTable.setEditTriggers(
            self.booksTable.EditTrigger.NoEditTriggers
        )
        self.booksTable.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.loansTable.setColumnCount(6)
        self.loansTable.setHorizontalHeaderLabels([
            "ID", "Книга", "Читатель", "Дата выдачи", "Вернуть до", "Статус"
        ])
        self.loansTable.setColumnHidden(0, True)
        self.loansTable.setEditTriggers(
            self.loansTable.EditTrigger.NoEditTriggers
        )
        self.statusbar.showMessage("База данных готова к работе")

    def connect_signals(self):
        self.searchEdit.textChanged.connect(self.refresh_books)
        self.genreCombo.currentTextChanged.connect(self.refresh_books)
        self.availabilityCombo.currentTextChanged.connect(self.refresh_books)
        self.addButton.clicked.connect(self.add_book)
        self.editButton.clicked.connect(self.edit_selected_book)
        self.deleteButton.clicked.connect(self.delete_selected_book)
        self.refreshButton.clicked.connect(self.refresh_all)
        self.issueButton.clicked.connect(self.issue_selected_book)
        self.returnButton.clicked.connect(self.return_selected_loan)
        self.exportButton.clicked.connect(self.export_csv)
        self.booksTable.itemSelectionChanged.connect(self.show_selected_book)
        self.booksTable.cellDoubleClicked.connect(self.edit_selected_book)
        self.booksTable.customContextMenuRequested.connect(self.show_book_menu)
        self.loansTable.cellDoubleClicked.connect(self.show_loan_details)
        self.coverLabel.mousePressEvent = self.cover_clicked

    def create_actions(self):
        """Горячие клавиши — отдельные QAction главного окна."""
        self.add_action = QAction("Добавить книгу", self)
        self.add_action.setShortcut(QKeySequence("Ctrl+N"))
        self.add_action.triggered.connect(self.add_book)
        self.addAction(self.add_action)

        self.search_action = QAction("Поиск", self)
        self.search_action.setShortcut(QKeySequence("Ctrl+F"))
        self.search_action.triggered.connect(self.focus_search)
        self.addAction(self.search_action)

        self.delete_action = QAction("Удалить", self)
        self.delete_action.setShortcut(QKeySequence("Delete"))
        self.delete_action.triggered.connect(self.delete_selected_book)
        self.addAction(self.delete_action)

        self.refresh_action = QAction("Обновить", self)
        self.refresh_action.setShortcut(QKeySequence("F5"))
        self.refresh_action.triggered.connect(self.refresh_all)
        self.addAction(self.refresh_action)

    def focus_search(self):
        self.searchEdit.setFocus()
        self.searchEdit.selectAll()

    def refresh_all(self):
        self.refresh_genres()
        self.refresh_books()
        self.refresh_loans()
        self.refresh_statistics()

    def refresh_genres(self):
        current = self.genreCombo.currentText()
        self.genreCombo.blockSignals(True)
        self.genreCombo.clear()
        self.genreCombo.addItem("Все жанры")
        self.genreCombo.addItems(self.db.get_genres())
        index = self.genreCombo.findText(current)
        if index >= 0:
            self.genreCombo.setCurrentIndex(index)
        self.genreCombo.blockSignals(False)

    def refresh_books(self):
        rows = self.db.get_books(
            self.searchEdit.text(),
            self.genreCombo.currentText(),
            self.availabilityCombo.currentText()
        )
        self.booksTable.setRowCount(len(rows))
        for row_index, book in enumerate(rows):
            values = [
                book["id"], book["title"], book["author"], book["genre"],
                book["year"] or "", book["quantity"], book["available"]
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, book["id"])
                self.booksTable.setItem(row_index, column, item)
        self.booksTable.resizeColumnsToContents()
        self.statusbar.showMessage(f"Найдено книг: {len(rows)}")

    def refresh_loans(self):
        rows = self.db.get_loans()
        self.loansTable.setRowCount(len(rows))
        for row_index, loan in enumerate(rows):
            values = [
                loan["id"], loan["title"], loan["full_name"],
                loan["issue_date"], loan["due_date"], loan["status"]
            ]
            for column, value in enumerate(values):
                self.loansTable.setItem(
                    row_index, column, QTableWidgetItem(str(value))
                )
        self.loansTable.resizeColumnsToContents()

    def refresh_statistics(self):
        stats = self.db.get_statistics()
        self.booksCountLabel.setText(str(stats["books"]))
        self.copiesCountLabel.setText(str(stats["copies"]))
        self.availableCountLabel.setText(str(stats["available"]))
        self.loansCountLabel.setText(str(stats["active_loans"]))
        self.readersCountLabel.setText(str(stats["readers"]))

    def selected_book(self):
        row = self.booksTable.currentRow()
        if row < 0:
            return None
        item = self.booksTable.item(row, 0)
        if item is None:
            return None
        return int(item.text())

    def show_selected_book(self):
        book_id = self.selected_book()
        self.selected_book_id = book_id
        if book_id is None:
            self.coverLabel.setText("Выберите книгу")
            self.descriptionLabel.setText("Описание книги появится здесь.")
            return
        book = self.db.get_book(book_id)
        self.descriptionLabel.setText(book["description"] or "Описание отсутствует.")
        path = book["cover_path"]
        if path and Path(path).exists():
            pixmap = QPixmap(path)
            if not pixmap.isNull():
                self.coverLabel.setPixmap(pixmap)
                return
        default_cover = self.project_dir / "assets" / "default_cover.png"
        self.coverLabel.setPixmap(QPixmap(str(default_cover)))

    def add_book(self):
        dialog = BookDialog(self.project_dir / "ui" / "book_dialog.ui", self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.db.add_book(dialog.get_data())
                self.refresh_all()
                self.statusbar.showMessage("Книга добавлена", 4000)
            except Exception as error:
                QMessageBox.critical(self, "Ошибка", str(error))

    def edit_selected_book(self, *_):
        book_id = self.selected_book()
        if book_id is None:
            QMessageBox.information(self, "Редактирование", "Сначала выберите книгу.")
            return
        book = self.db.get_book(book_id)
        dialog = BookDialog(
            self.project_dir / "ui" / "book_dialog.ui", self, book
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                self.db.update_book(book_id, dialog.get_data())
                self.refresh_all()
            except Exception as error:
                QMessageBox.warning(self, "Не удалось сохранить", str(error))

    def delete_selected_book(self):
        book_id = self.selected_book()
        if book_id is None:
            QMessageBox.information(self, "Удаление", "Выберите книгу.")
            return
        answer = QMessageBox.question(
            self, "Подтверждение",
            "Вы действительно хотите удалить выбранную книгу?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self.db.delete_book(book_id)
                self.refresh_all()
                self.coverLabel.setText("Выберите книгу")
            except Exception as error:
                QMessageBox.warning(self, "Удаление невозможно", str(error))

    def issue_selected_book(self):
        book_id = self.selected_book()
        if book_id is None:
            QMessageBox.information(self, "Выдача", "Выберите книгу в каталоге.")
            return
        readers = self.db.get_readers()
        if not readers:
            QMessageBox.warning(self, "Читатели", "Сначала добавьте читателя.")
            return
        names = [f'{reader["full_name"]} (ID {reader["id"]})' for reader in readers]
        selected, accepted = QInputDialog.getItem(
            self, "Оформление выдачи", "Выберите читателя:", names, 0, False
        )
        if not accepted:
            return
        reader_id = readers[names.index(selected)]["id"]
        try:
            self.db.create_loan(book_id, reader_id)
            self.refresh_all()
            QMessageBox.information(self, "Готово", "Книга выдана на 14 дней.")
        except Exception as error:
            QMessageBox.warning(self, "Выдача не оформлена", str(error))

    def selected_loan_id(self):
        row = self.loansTable.currentRow()
        if row < 0:
            return None
        item = self.loansTable.item(row, 0)
        return int(item.text()) if item else None

    def return_selected_loan(self):
        loan_id = self.selected_loan_id()
        if loan_id is None:
            QMessageBox.information(self, "Возврат", "Выберите выдачу.")
            return
        try:
            self.db.return_loan(loan_id)
            self.refresh_all()
            QMessageBox.information(self, "Возврат", "Книга возвращена в библиотеку.")
        except Exception as error:
            QMessageBox.warning(self, "Ошибка возврата", str(error))

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт каталога", "books.csv", "CSV-файлы (*.csv)"
        )
        if not path:
            return
        rows = self.db.export_books()
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file, delimiter=";")
                writer.writerow([
                    "ID", "Название", "Автор", "Жанр", "Год",
                    "ISBN", "Тираж", "Доступно", "Описание"
                ])
                for book in rows:
                    writer.writerow([
                        book["id"], book["title"], book["author"],
                        book["genre"], book["year"], book["isbn"],
                        book["quantity"], book["available"], book["description"]
                    ])
            QMessageBox.information(self, "Экспорт", "Файл успешно сохранён.")
        except OSError as error:
            QMessageBox.critical(self, "Ошибка экспорта", str(error))

    def show_book_menu(self, position):
        menu = QMenu(self)
        edit_action = menu.addAction("Редактировать")
        issue_action = menu.addAction("Выдать читателю")
        delete_action = menu.addAction("Удалить")
        chosen = menu.exec(self.booksTable.viewport().mapToGlobal(position))
        if chosen == edit_action:
            self.edit_selected_book()
        elif chosen == issue_action:
            self.issue_selected_book()
        elif chosen == delete_action:
            self.delete_selected_book()

    def show_loan_details(self, row, column):
        loan_id = self.loansTable.item(row, 0).text()
        title = self.loansTable.item(row, 1).text()
        reader = self.loansTable.item(row, 2).text()
        due = self.loansTable.item(row, 4).text()
        QMessageBox.information(
            self, "Информация о выдаче",
            f"Номер выдачи: {loan_id}\nКнига: {title}\n"
            f"Читатель: {reader}\nВернуть до: {due}"
        )

    def cover_clicked(self, event):
        """Обработчик щелчка мышью по области обложки."""
        if event.button() == Qt.MouseButton.LeftButton:
            if self.selected_book_id is not None:
                book = self.db.get_book(self.selected_book_id)
                QMessageBox.information(
                    self, "Обложка",
                    f"Вы выбрали книгу «{book['title']}»."
                )
        QLabel.mousePressEvent(self.coverLabel, event)

    def keyPressEvent(self, event):
        """Дополнительная обработка клавиатуры на уровне окна."""
        if event.key() == Qt.Key.Key_Escape:
            self.searchEdit.clear()
            self.booksTable.clearSelection()
        elif event.key() == Qt.Key.Key_Return and self.searchEdit.hasFocus():
            self.refresh_books()
        else:
            super().keyPressEvent(event)
