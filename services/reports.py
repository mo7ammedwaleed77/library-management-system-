"""Report queries (GROUP BY / COUNT / ORDER BY).   Owner: Person 5

Each report is a function that returns rows, plus an entry in REPORTS that the
Reports screen uses to build its drop-down list and table columns.
"""
from datetime import date

from config import FINE_PER_DAY
from database.db import get_connection


def most_borrowed_books(limit=10):
    """Report 1: books ranked by number of loans."""
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT b.title, a.name AS author, COUNT(l.id) AS times_borrowed
            FROM loans l
            JOIN books b   ON b.id = l.book_id
            JOIN authors a ON a.id = b.author_id
            GROUP BY b.id
            ORDER BY times_borrowed DESC, b.title
            LIMIT ?
        """, (limit,)).fetchall()
    finally:
        conn.close()


def overdue_books_report():
    """Report 2: books that should already be back, with the member and the days late."""
    today = date.today().isoformat()
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT b.title, m.name AS member, m.phone, l.due_date,
                   CAST(julianday(?) - julianday(l.due_date) AS INTEGER) AS days_overdue
            FROM loans l
            JOIN books b   ON b.id = l.book_id
            JOIN members m ON m.id = l.member_id
            WHERE l.return_date IS NULL AND l.due_date < ?
            ORDER BY days_overdue DESC, b.title
        """, (today, today)).fetchall()
    finally:
        conn.close()


def loans_per_month():
    """Report 3: number of loans in each month (strftime cuts the date to YYYY-MM)."""
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT strftime('%Y-%m', loan_date) AS month,
                   COUNT(*) AS loans,
                   SUM(CASE WHEN return_date IS NOT NULL THEN 1 ELSE 0 END) AS returned,
                   SUM(CASE WHEN return_date IS NULL THEN 1 ELSE 0 END) AS still_out
            FROM loans
            GROUP BY month
            ORDER BY month
        """).fetchall()
    finally:
        conn.close()


def books_per_category():
    """Report 4: how the collection is spread over the categories."""
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT c.name AS category,
                   COUNT(b.id)                          AS titles,
                   COALESCE(SUM(b.copies_total), 0)     AS copies,
                   COALESCE(SUM(MAX(0, b.copies_available - (SELECT COUNT(*) FROM preorders p
                       WHERE p.book_id = b.id AND p.status = 'ready'))), 0) AS available,
                   (SELECT COUNT(*) FROM loans l
                      JOIN books b2 ON b2.id = l.book_id
                     WHERE b2.category_id = c.id)       AS times_borrowed
            FROM categories c
            LEFT JOIN books b ON b.category_id = c.id
            GROUP BY c.id
            ORDER BY titles DESC, c.name
        """).fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------- used by the Reports screen
def _rows_most_borrowed():
    return [(rank, r["title"], r["author"], r["times_borrowed"])
            for rank, r in enumerate(most_borrowed_books(), start=1)]


def _rows_overdue():
    return [(r["title"], r["member"], r["phone"] or "", r["due_date"], r["days_overdue"],
             r["days_overdue"] * FINE_PER_DAY) for r in overdue_books_report()]


def _rows_per_month():
    return [(r["month"], r["loans"], r["returned"], r["still_out"]) for r in loans_per_month()]


def _rows_per_category():
    return [(r["category"], r["titles"], r["copies"], r["available"], r["times_borrowed"])
            for r in books_per_category()]


# columns = (heading, width, anchor)
REPORTS = [
    {"key": "most_borrowed", "title": "Most borrowed books",
     "description": "Which books are the most popular. Useful to decide which titles need more copies.",
     "columns": [("#", 50, "center"), ("Title", 320, "w"), ("Author", 220, "w"), ("Times borrowed", 130, "center")],
     "run": _rows_most_borrowed},
    {"key": "overdue", "title": "Overdue books",
     "description": "Books that should already be back, with the member to contact and the fine so far.",
     "columns": [("Title", 260, "w"), ("Member", 170, "w"), ("Phone", 120, "w"),
                 ("Due date", 100, "center"), ("Days late", 80, "center"), ("Fine", 80, "center")],
     "run": _rows_overdue},
    {"key": "per_month", "title": "Loans per month",
     "description": "How library activity changes over time, and how many loans are still open.",
     "columns": [("Month", 140, "center"), ("Loans", 120, "center"),
                 ("Returned", 120, "center"), ("Still borrowed", 140, "center")],
     "run": _rows_per_month},
    {"key": "per_category", "title": "Books per category",
     "description": "How the collection is distributed, and which categories are borrowed the most.",
     "columns": [("Category", 220, "w"), ("Titles", 100, "center"), ("Copies", 100, "center"),
                 ("Available", 100, "center"), ("Times borrowed", 140, "center")],
     "run": _rows_per_category},
]


def get_report(key):
    """The definition (title, columns, ...) of one report."""
    for report in REPORTS:
        if report["key"] == key:
            return report
    raise ValueError("Unknown report.")


def run_report(key):
    """Rows (tuples) of one report, ready for a table or a CSV file."""
    return get_report(key)["run"]()
