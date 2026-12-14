"""Book requests submitted by members and reviewed by library staff."""
from datetime import date, datetime, timedelta
import sqlite3

from config import LOAN_DAYS, MAX_ACTIVE_LOANS_PER_MEMBER
from database.db import get_connection

REQUEST_RETENTION = timedelta(hours=24)


def _now():
    """Use one consistent local timestamp format for decisions and expiry checks."""
    return datetime.now().replace(microsecond=0)


def _cleanup_expired_requests(conn, now=None):
    """Delete only decided requests whose 24-hour retention period has elapsed."""
    now = now or _now()
    # Older database rows may have a decision status but no timestamp. Start
    # their retention period now instead of deleting them unexpectedly.
    conn.execute(
        """UPDATE book_requests
           SET reviewed_date = ?
           WHERE status IN ('accepted', 'rejected') AND reviewed_date IS NULL""",
        (now.isoformat(timespec="seconds"),),
    )
    cutoff = (now - REQUEST_RETENTION).isoformat(timespec="seconds")
    cursor = conn.execute(
        """DELETE FROM book_requests
           WHERE status IN ('accepted', 'rejected') AND reviewed_date <= ?""",
        (cutoff,),
    )
    return cursor.rowcount


def cleanup_expired_requests(now=None):
    """Public cleanup hook used on application startup and periodically."""
    conn = get_connection()
    try:
        with conn:
            return _cleanup_expired_requests(conn, now)
    finally:
        conn.close()


def request_time_left(status, reviewed_date, now=None):
    """Return an HH:MM:SS countdown for decided requests; pending has no timer."""
    if status == "pending":
        return "Waiting for decision"
    if not reviewed_date:
        return "24:00:00"
    try:
        reviewed_at = datetime.fromisoformat(reviewed_date)
    except (TypeError, ValueError):
        return "24:00:00"
    now = now or _now()
    remaining = max(0, int((reviewed_at + REQUEST_RETENTION - now).total_seconds()))
    hours, rest = divmod(remaining, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def create_request(member_id, book_id, quantity):
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise ValueError("Quantity must be a whole number.")
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")
    conn = get_connection()
    try:
        with conn:
            book = conn.execute(
                """SELECT title, copies_available - (SELECT COUNT(*) FROM preorders p
                   WHERE p.book_id = books.id AND p.status = 'ready') AS available
                   FROM books WHERE id = ?""", (book_id,)
            ).fetchone()
            if book is None:
                raise ValueError("This book no longer exists.")
            if quantity > book["available"]:
                raise ValueError(f"Only {book['available']} unreserved copy/copies are currently available.")
            pending = conn.execute(
                "SELECT 1 FROM book_requests WHERE member_id = ? AND book_id = ? AND status = 'pending'",
                (member_id, book_id)).fetchone()
            if pending:
                raise ValueError("You already have a pending request for this book.")
            conn.execute(
                "INSERT INTO book_requests (member_id, book_id, quantity, request_date) VALUES (?, ?, ?, ?)",
                (member_id, book_id, quantity, date.today().isoformat()),
            )
    finally:
        conn.close()


def list_requests(member_id=None):
    conn = get_connection()
    try:
        with conn:
            _cleanup_expired_requests(conn)
            sql = """SELECT r.id, r.member_id, r.book_id, r.quantity, r.request_date,
                            r.status, r.reviewed_by, r.reviewed_date,
                            m.name AS member_name, b.title AS book_title
                     FROM book_requests r JOIN members m ON m.id=r.member_id
                     JOIN books b ON b.id=r.book_id"""
            params = []
            if member_id is not None:
                sql += " WHERE r.member_id = ?"
                params.append(member_id)
            return conn.execute(sql + " ORDER BY r.id DESC", params).fetchall()
    finally:
        conn.close()


def decide_request(request_id, staff_user_id, decision):
    if decision not in ("accepted", "rejected"):
        raise ValueError("Invalid decision.")
    conn = get_connection()
    try:
        with conn:
            request = conn.execute(
                "SELECT * FROM book_requests WHERE id = ? AND status = 'pending'", (request_id,)
            ).fetchone()
            if request is None:
                raise ValueError("This request has already been processed or no longer exists.")

            if decision == "accepted":
                member_id, book_id, quantity = request["member_id"], request["book_id"], request["quantity"]
                member = conn.execute("SELECT name FROM members WHERE id = ?", (member_id,)).fetchone()
                book = conn.execute(
                    """SELECT copies_available - (SELECT COUNT(*) FROM preorders p
                       WHERE p.book_id = books.id AND p.status = 'ready') AS available
                       FROM books WHERE id = ?""", (book_id,)
                ).fetchone()
                if book is None or book["available"] < quantity:
                    raise ValueError("There are not enough unreserved copies to accept this request.")
                today = date.today()
                overdue = conn.execute(
                    "SELECT COUNT(*) FROM loans WHERE member_id=? AND return_date IS NULL AND due_date < ?",
                    (member_id, today.isoformat()),
                ).fetchone()[0]
                if overdue:
                    raise ValueError(f"{member['name']} has overdue books and must return them first.")
                active = conn.execute(
                    "SELECT COUNT(*) FROM loans WHERE member_id=? AND return_date IS NULL", (member_id,)
                ).fetchone()[0]
                if active + quantity > MAX_ACTIVE_LOANS_PER_MEMBER:
                    raise ValueError(f"This member can hold only {MAX_ACTIVE_LOANS_PER_MEMBER} books at a time.")
                conn.execute(
                    "UPDATE books SET copies_available = copies_available - ? WHERE id = ?",
                    (quantity, book_id),
                )
                due = (today + timedelta(days=LOAN_DAYS)).isoformat()
                for _ in range(quantity):
                    conn.execute(
                        """INSERT INTO loans
                           (book_id, member_id, issued_by, loan_date, due_date)
                           VALUES (?, ?, ?, ?, ?)""",
                        (book_id, member_id, staff_user_id, today.isoformat(), due),
                    )

            # Keep the decision visible for 24 hours. If issuing loans fails,
            # the transaction rolls back and the request remains pending.
            reviewed_at = _now().isoformat(timespec="seconds")
            cursor = conn.execute(
                """UPDATE book_requests
                   SET status = ?, reviewed_by = ?, reviewed_date = ?
                   WHERE id = ? AND status = 'pending'""",
                (decision, staff_user_id, reviewed_at, request_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("This request has already been processed or no longer exists.")
    finally:
        conn.close()
