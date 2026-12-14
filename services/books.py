"""Book operations: list, search, filter, add, edit, delete.   Owner: Person 3

Pattern used everywhere:
    open connection -> run SQL with ? placeholders -> close
NEVER build SQL with f-strings (SQL injection). Always use ? placeholders.
`with conn:` makes a group of changes ONE transaction: all saved, or all cancelled on error.
"""
from datetime import date

from database.db import get_connection
from services import validators

_SELECT = """
    SELECT b.id, b.title, a.name AS author, c.name AS category,
           b.publish_year, b.copies_total,
           MAX(0, b.copies_available - (SELECT COUNT(*) FROM preorders p
               WHERE p.book_id = b.id AND p.status = 'ready')) AS copies_available
    FROM books b
    JOIN authors a    ON a.id = b.author_id
    JOIN categories c ON c.id = b.category_id
"""


def _like(text):
    """Build a LIKE pattern; % and _ typed by the user are treated as normal characters."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# ---------------------------------------------------------------- reading
def search_books(keyword="", category_id=None, status=None):
    """Search by title/author (LIKE) and filter by category and availability.

    status: None = all | "available" = at least one copy on the shelf
            | "borrowed" = every copy is out (no copy left)
    """
    conditions, params = [], []
    keyword = (keyword or "").strip()
    if keyword:
        conditions.append("(b.title LIKE ? ESCAPE '\\' OR a.name LIKE ? ESCAPE '\\')")
        params += [_like(keyword), _like(keyword)]
    if category_id:
        conditions.append("b.category_id = ?")
        params.append(category_id)
    public_available = "(b.copies_available - (SELECT COUNT(*) FROM preorders p " \
                       "WHERE p.book_id = b.id AND p.status = 'ready'))"
    if status == "available":
        conditions.append(public_available + " > 0")
    elif status == "borrowed":
        conditions.append(public_available + " <= 0")

    sql = _SELECT
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY b.title"

    conn = get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def get_all_books():
    return search_books()


def get_book(book_id):
    """One book (same columns as search_books) or None."""
    conn = get_connection()
    try:
        return conn.execute(_SELECT + " WHERE b.id = ?", (book_id,)).fetchone()
    finally:
        conn.close()


def get_categories():
    conn = get_connection()
    try:
        return conn.execute("SELECT id, name FROM categories ORDER BY name").fetchall()
    finally:
        conn.close()


def get_author_names():
    conn = get_connection()
    try:
        return [row["name"] for row in conn.execute("SELECT name FROM authors ORDER BY name")]
    finally:
        conn.close()


# ---------------------------------------------------------------- helpers
def _clean_fields(title, author_name, publish_year, copies_total):
    title = validators.require_text(title, "Title", 200)
    author = validators.require_text(author_name, "Author", 100)
    year = validators.parse_int(publish_year, "Publish year", 1, date.today().year, required=False)
    copies = validators.parse_int(copies_total, "Number of copies", 1, 1000)
    return title, author, year, copies


def _check_category(conn, category_id):
    exists = category_id and conn.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone()
    if not exists:
        raise ValueError("Please choose a category.")


def _get_or_create_author(conn, name):
    row = conn.execute("SELECT id FROM authors WHERE name = ? COLLATE NOCASE", (name,)).fetchone()
    if row:
        return row["id"]
    return conn.execute("INSERT INTO authors (name) VALUES (?)", (name,)).lastrowid


def _check_duplicate(conn, title, author_id, ignore_id=None):
    row = conn.execute(
        "SELECT id FROM books WHERE title = ? COLLATE NOCASE AND author_id = ? AND id != ?",
        (title, author_id, ignore_id or 0)).fetchone()
    if row:
        raise ValueError("This book already exists for the same author. "
                         "Edit it to change the number of copies.")


# ---------------------------------------------------------------- changes
def add_book(title, author_name, category_id, publish_year, copies_total):
    """Validate, find-or-create the author, then INSERT. Returns the new book id."""
    title, author, year, copies = _clean_fields(title, author_name, publish_year, copies_total)
    conn = get_connection()
    try:
        with conn:                                   # one transaction
            _check_category(conn, category_id)
            author_id = _get_or_create_author(conn, author)
            _check_duplicate(conn, title, author_id)
            cursor = conn.execute(
                "INSERT INTO books (title, author_id, category_id, publish_year, copies_total, copies_available) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (title, author_id, category_id, year, copies, copies))
            return cursor.lastrowid
    finally:
        conn.close()


def update_book(book_id, title, author_name, category_id, publish_year, copies_total):
    """Edit a book. The number of copies currently borrowed is preserved."""
    title, author, year, copies = _clean_fields(title, author_name, publish_year, copies_total)
    conn = get_connection()
    try:
        with conn:
            current = conn.execute(
                "SELECT copies_total, copies_available FROM books WHERE id = ?", (book_id,)).fetchone()
            if current is None:
                raise ValueError("This book no longer exists.")
            borrowed = current["copies_total"] - current["copies_available"]
            reserved = conn.execute(
                "SELECT COUNT(*) FROM preorders WHERE book_id = ? AND status = 'ready'", (book_id,)
            ).fetchone()[0]
            unavailable = borrowed + reserved
            if copies < unavailable:
                raise ValueError(f"{borrowed} copies are borrowed and {reserved} are reserved for preorders, "
                                 f"so the total cannot be less than {unavailable}.")
            _check_category(conn, category_id)
            author_id = _get_or_create_author(conn, author)
            _check_duplicate(conn, title, author_id, ignore_id=book_id)
            conn.execute(
                "UPDATE books SET title = ?, author_id = ?, category_id = ?, publish_year = ?, "
                "copies_total = ?, copies_available = ? WHERE id = ?",
                (title, author_id, category_id, year, copies, copies - borrowed, book_id))
    finally:
        conn.close()


def delete_book(book_id):
    """Delete a book. Books with loan records are protected (the history must stay)."""
    conn = get_connection()
    try:
        with conn:
            loans = conn.execute("SELECT COUNT(*) FROM loans WHERE book_id = ?", (book_id,)).fetchone()[0]
            if loans:
                raise ValueError(f"This book has {loans} loan record(s) and cannot be deleted.")
            preorders = conn.execute(
                "SELECT COUNT(*) FROM preorders WHERE book_id = ?", (book_id,)
            ).fetchone()[0]
            if preorders:
                raise ValueError(f"This book has {preorders} preorder record(s) and cannot be deleted.")
            conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    finally:
        conn.close()
