"""FIFO preorder queue with automatic three-day pickup holds."""
from datetime import datetime, timedelta

from config import PREORDER_PICKUP_DAYS
from database.db import get_connection


def _now():
    return datetime.now().replace(microsecond=0)


def _ready_count(conn, book_id):
    return conn.execute(
        "SELECT COUNT(*) FROM preorders WHERE book_id = ? AND status = 'ready'", (book_id,)
    ).fetchone()[0]


def _unreserved_available(conn, book_id):
    row = conn.execute("SELECT copies_available FROM books WHERE id = ?", (book_id,)).fetchone()
    return max(0, row["copies_available"] - _ready_count(conn, book_id)) if row else 0


def promote_preorders(now=None):
    """Expire missed pickups and reserve every available copy for FIFO waiters."""
    now = now or _now()
    now_text = now.isoformat(sep=" ")
    cutoff = (now - timedelta(days=PREORDER_PICKUP_DAYS)).isoformat(sep=" ")
    conn = get_connection()
    try:
        with conn:
            expired = conn.execute(
                """UPDATE preorders SET status = 'cancelled'
                   WHERE status = 'ready' AND ready_date <= ?""",
                (cutoff,),
            ).rowcount
            book_ids = [row[0] for row in conn.execute(
                "SELECT DISTINCT book_id FROM preorders WHERE status = 'waiting' ORDER BY book_id"
            )]
            promoted = 0
            for book_id in book_ids:
                slots = _unreserved_available(conn, book_id)
                for _ in range(slots):
                    first = conn.execute(
                        """SELECT id FROM preorders WHERE book_id = ? AND status = 'waiting'
                           ORDER BY preorder_date ASC, id ASC LIMIT 1""",
                        (book_id,),
                    ).fetchone()
                    if first is None:
                        break
                    conn.execute(
                        "UPDATE preorders SET status = 'ready', ready_date = ? WHERE id = ? AND status = 'waiting'",
                        (now_text, first["id"]),
                    )
                    promoted += 1
            return {"expired": expired, "promoted": promoted}
    finally:
        conn.close()


def create_preorder(member_id, book_id):
    """Join the FIFO queue when every currently free copy is already reserved or borrowed."""
    promote_preorders()
    conn = get_connection()
    try:
        with conn:
            book = conn.execute(
                "SELECT title FROM books WHERE id = ?", (book_id,)
            ).fetchone()
            if book is None:
                raise ValueError("This book no longer exists.")
            if _unreserved_available(conn, book_id) > 0:
                raise ValueError("A copy is available now. Please use the regular book request option.")
            pending = conn.execute(
                "SELECT 1 FROM preorders WHERE member_id = ? AND book_id = ? AND status IN ('waiting', 'ready')",
                (member_id, book_id),
            ).fetchone()
            if pending:
                raise ValueError("You already have an active preorder for this book.")
            conn.execute(
                "INSERT INTO preorders (member_id, book_id, preorder_date) VALUES (?, ?, ?)",
                (member_id, book_id, _now().isoformat(sep=" ")),
            )
    finally:
        conn.close()


def list_preorders(member_id=None):
    """Return queue first in FIFO order, then completed/cancelled history."""
    promote_preorders()
    sql = """SELECT p.id, p.member_id, p.book_id, p.preorder_date, p.ready_date, p.status,
                    p.fulfilled_by, p.fulfilled_date, m.name AS member_name,
                    b.title AS book_title,
                    MAX(0, b.copies_available - (SELECT COUNT(*) FROM preorders rp
                        WHERE rp.book_id = b.id AND rp.status = 'ready')) AS available_for_queue
             FROM preorders p
             JOIN members m ON m.id = p.member_id
             JOIN books b ON b.id = p.book_id"""
    params = []
    if member_id is not None:
        sql += " WHERE p.member_id = ?"
        params.append(member_id)
    sql += " ORDER BY CASE p.status WHEN 'ready' THEN 0 WHEN 'waiting' THEN 1 ELSE 2 END, " \
           "CASE WHEN p.status IN ('ready', 'waiting') THEN p.preorder_date END ASC, " \
           "CASE WHEN p.status IN ('fulfilled', 'cancelled') THEN p.preorder_date END DESC, p.id ASC"
    conn = get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def pickup_preorder(preorder_id, staff_user_id):
    """Record the loan when the member collects their ready preorder."""
    promote_preorders()
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT id, member_id, book_id FROM preorders WHERE id = ? AND status = 'ready'",
            (preorder_id,),
        ).fetchone()
        if row is None:
            raise ValueError("This preorder is no longer ready for pickup. Its hold may have expired.")
        from services.loans import borrow_book
        return borrow_book(row["book_id"], row["member_id"], staff_user_id, preorder_id=preorder_id)
    finally:
        conn.close()
