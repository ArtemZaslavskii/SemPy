"""Слой доступа к SQLite: книги, читатели и выдачи."""
import sqlite3
from pathlib import Path
from datetime import date, timedelta


class LibraryDatabase:
    """Инкапсулирует SQL-запросы и транзакции приложения."""

    def __init__(self, database_path):
        self.database_path = Path(database_path)
        self.connection = sqlite3.connect(str(self.database_path))
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.create_tables()
        self.seed_demo_data()

    def create_tables(self):
        """Создаёт связанные таблицы при первом запуске."""
        with self.connection:
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS books (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    genre TEXT DEFAULT '',
                    year INTEGER,
                    isbn TEXT DEFAULT '',
                    quantity INTEGER NOT NULL DEFAULT 1,
                    available INTEGER NOT NULL DEFAULT 1,
                    description TEXT DEFAULT '',
                    cover_path TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
            """)
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS readers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    email TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
            """)
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS loans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    book_id INTEGER NOT NULL,
                    reader_id INTEGER NOT NULL,
                    issue_date TEXT NOT NULL,
                    due_date TEXT NOT NULL,
                    return_date TEXT,
                    status TEXT NOT NULL DEFAULT 'Выдана',
                    FOREIGN KEY(book_id) REFERENCES books(id),
                    FOREIGN KEY(reader_id) REFERENCES readers(id)
                )
            """)
            self.connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_books_title ON books(title)"
            )
            self.connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_loans_status ON loans(status)"
            )

    def seed_demo_data(self):
        """Добавляет демонстрационные записи, если база ещё пустая."""
        count = self.connection.execute(
            "SELECT COUNT(*) FROM books"
        ).fetchone()[0]
        if count:
            return
        examples = [
            ("Мастер и Маргарита", "Михаил Булгаков", "Роман", 1967, 3,
             "Классический роман о Москве и вечных вопросах."),
            ("Преступление и наказание", "Фёдор Достоевский", "Роман", 1866, 2,
             "Роман о нравственном выборе и ответственности."),
            ("Война и мир", "Лев Толстой", "Эпос", 1869, 2,
             "История нескольких семей на фоне исторических событий."),
            ("Python. К вершинам мастерства", "Лучано Рамальо",
             "Программирование", 2022, 4, "Книга о языке Python."),
            ("Чистый код", "Роберт Мартин", "Программирование", 2018, 2,
             "Практики написания понятного и поддерживаемого кода."),
        ]
        today = date.today().isoformat()
        with self.connection:
            for title, author, genre, year, quantity, description in examples:
                self.connection.execute("""
                    INSERT INTO books
                    (title, author, genre, year, quantity, available,
                     description, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (title, author, genre, year, quantity, quantity,
                      description, today))
            self.connection.execute("""
                INSERT INTO readers(full_name, email, phone, created_at)
                VALUES (?, ?, ?, ?)
            """, ("Иван Иванов", "ivan@example.com", "+7 900 000-00-00", today))

    def get_books(self, search="", genre="Все жанры", availability="Все"):
        """Возвращает книги с фильтрами поиска."""
        query = "SELECT * FROM books WHERE 1=1"
        params = []
        if search.strip():
            pattern = f"%{search.strip()}%"
            query += " AND (title LIKE ? OR author LIKE ? OR isbn LIKE ?)"
            params.extend([pattern, pattern, pattern])
        if genre and genre != "Все жанры":
            query += " AND genre = ?"
            params.append(genre)
        if availability == "Есть в наличии":
            query += " AND available > 0"
        elif availability == "Нет в наличии":
            query += " AND available = 0"
        query += " ORDER BY title COLLATE NOCASE"
        return self.connection.execute(query, params).fetchall()

    def get_book(self, book_id):
        return self.connection.execute(
            "SELECT * FROM books WHERE id = ?", (book_id,)
        ).fetchone()

    def add_book(self, data):
        """Создаёт книгу. Возвращает идентификатор новой записи."""
        with self.connection:
            cursor = self.connection.execute("""
                INSERT INTO books
                (title, author, genre, year, isbn, quantity, available,
                 description, cover_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data["title"], data["author"], data["genre"], data["year"],
                data["isbn"], data["quantity"], data["quantity"],
                data["description"], data["cover_path"], date.today().isoformat()
            ))
        return cursor.lastrowid

    def update_book(self, book_id, data):
        """Изменяет сведения о книге, сохраняя количество выданных экземпляров."""
        old = self.get_book(book_id)
        if old is None:
            raise ValueError("Книга не найдена.")
        borrowed = old["quantity"] - old["available"]
        if data["quantity"] < borrowed:
            raise ValueError("Нельзя установить тираж меньше числа выданных книг.")
        available = data["quantity"] - borrowed
        with self.connection:
            self.connection.execute("""
                UPDATE books
                SET title=?, author=?, genre=?, year=?, isbn=?, quantity=?,
                    available=?, description=?, cover_path=?
                WHERE id=?
            """, (
                data["title"], data["author"], data["genre"], data["year"],
                data["isbn"], data["quantity"], available,
                data["description"], data["cover_path"], book_id
            ))

    def delete_book(self, book_id):
        """Удаляет книгу, если по ней нет активной выдачи."""
        active = self.connection.execute("""
            SELECT COUNT(*) FROM loans
            WHERE book_id=? AND status='Выдана'
        """, (book_id,)).fetchone()[0]
        if active:
            raise ValueError("Нельзя удалить книгу, пока экземпляр выдан читателю.")
        with self.connection:
            self.connection.execute("DELETE FROM loans WHERE book_id=?", (book_id,))
            self.connection.execute("DELETE FROM books WHERE id=?", (book_id,))

    def get_genres(self):
        rows = self.connection.execute("""
            SELECT DISTINCT genre FROM books
            WHERE genre <> '' ORDER BY genre
        """).fetchall()
        return [row["genre"] for row in rows]

    def get_readers(self):
        return self.connection.execute(
            "SELECT * FROM readers ORDER BY full_name"
        ).fetchall()

    def add_reader(self, full_name, email="", phone=""):
        with self.connection:
            cursor = self.connection.execute("""
                INSERT INTO readers(full_name, email, phone, created_at)
                VALUES (?, ?, ?, ?)
            """, (full_name, email, phone, date.today().isoformat()))
        return cursor.lastrowid

    def create_loan(self, book_id, reader_id, days=14):
        """Оформляет выдачу и уменьшает число доступных экземпляров."""
        book = self.get_book(book_id)
        if book is None or book["available"] < 1:
            raise ValueError("Нет доступных экземпляров этой книги.")
        issue = date.today()
        due = issue + timedelta(days=days)
        with self.connection:
            self.connection.execute("""
                INSERT INTO loans(book_id, reader_id, issue_date, due_date)
                VALUES (?, ?, ?, ?)
            """, (book_id, reader_id, issue.isoformat(), due.isoformat()))
            self.connection.execute(
                "UPDATE books SET available=available-1 WHERE id=?", (book_id,)
            )

    def return_loan(self, loan_id):
        """Закрывает выдачу и возвращает экземпляр в фонд."""
        loan = self.connection.execute(
            "SELECT * FROM loans WHERE id=?", (loan_id,)
        ).fetchone()
        if loan is None or loan["status"] != "Выдана":
            raise ValueError("Активная выдача не найдена.")
        with self.connection:
            self.connection.execute("""
                UPDATE loans SET status='Возвращена', return_date=?
                WHERE id=?
            """, (date.today().isoformat(), loan_id))
            self.connection.execute(
                "UPDATE books SET available=available+1 WHERE id=?",
                (loan["book_id"],)
            )

    def get_loans(self, active_only=False):
        query = """
            SELECT loans.id, books.title, readers.full_name,
                   loans.issue_date, loans.due_date, loans.status,
                   loans.return_date
            FROM loans
            JOIN books ON books.id=loans.book_id
            JOIN readers ON readers.id=loans.reader_id
        """
        if active_only:
            query += " WHERE loans.status='Выдана'"
        query += " ORDER BY loans.issue_date DESC"
        return self.connection.execute(query).fetchall()

    def get_statistics(self):
        books = self.connection.execute(
            "SELECT COUNT(*) FROM books"
        ).fetchone()[0]
        copies = self.connection.execute(
            "SELECT COALESCE(SUM(quantity), 0) FROM books"
        ).fetchone()[0]
        available = self.connection.execute(
            "SELECT COALESCE(SUM(available), 0) FROM books"
        ).fetchone()[0]
        active = self.connection.execute(
            "SELECT COUNT(*) FROM loans WHERE status='Выдана'"
        ).fetchone()[0]
        readers = self.connection.execute(
            "SELECT COUNT(*) FROM readers"
        ).fetchone()[0]
        return {
            "books": books, "copies": copies, "available": available,
            "active_loans": active, "readers": readers
        }

    def export_books(self):
        """Возвращает все книги для экспорта в CSV."""
        return self.connection.execute(
            "SELECT * FROM books ORDER BY title"
        ).fetchall()

    def close(self):
        self.connection.close()
