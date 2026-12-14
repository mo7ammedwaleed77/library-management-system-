"""Borrowing, returning, overdue detection and fines.   Owner: Person 4

Settings (LOAN_DAYS, FINE_PER_DAY, MAX_ACTIVE_LOANS_PER_MEMBER) live in config.py.
Dates are ISO strings 'YYYY-MM-DD'; datetime.date / timedelta do the calculations.
"""
from datetime import date, datetime, timedelta

from config import FINE_PER_DAY, LOAN_DAYS, MAX_ACTIVE_LOANS_PER_MEMBER
from database.db import get_connection


# ---------------------------------------------------------------- overdue and fines
def days_overdue(due_date, return_date=None):
    """Days late. Compares with the return date, or with today while the book is still out."""
    due = date.fromisoformat(due_date)
    end = date.fromisoformat(return_date) if return_date else date.today()
    return max(0, (end - due).days)


def calculate_fine(due_date, return_date=None):
    """Fine = days late x FINE_PER_DAY."""
    return days_overdue(due_date, return_date) * FINE_PER_DAY


# ---------------------------------------------------------------- borrow / return
def borrow_book(book_id, member_id, issued_by, preorder_id=None):
    """Lend a book. Returns {"loan_id", "due_date"}; raises ValueError with a clear reason.

    Rules: the book must have a free copy; the member must not hold the same book,
    must not have overdue books, and must not exceed MAX_ACTIVE_LOANS_PER_MEMBER.
    The loan and the copy counter change together in ONE transaction.
    """
    from services.preorders import promote_preorders
    promote_preorders()
    conn = get_connection()
    try:
        with conn:                                     # rolls back automatically on any error
            if not book_id or conn.execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone() is None:
                raise ValueError("Please choose a book.")
            member = conn.execute("SELECT name FROM members WHERE id = ?", (member_id,)).fetchone() if member_id else None
            if member is None:
                raise ValueError("Please choose a member.")

            today = date.today()
            overdue = conn.execute(
                "SELECT COUNT(*) FROM loans WHERE member_id = ? AND return_date IS NULL AND due_date < ?",
                (member_id, today.isoformat())).fetchone()[0]
            if overdue:
                raise ValueError(f"{member['name']} has {overdue} overdue book(s). "
                                 "They must be returned first.")
            active = conn.execute(
                "SELECT COUNT(*) FROM loans WHERE member_id = ? AND return_date IS NULL",
                (member_id,)).fetchone()[0]
            if active >= MAX_ACTIVE_LOANS_PER_MEMBER:
                raise ValueError(f"{member['name']} already holds {active} books "
                                 f"(maximum {MAX_ACTIVE_LOANS_PER_MEMBER}).")
            same_book = conn.execute(
                "SELECT 1 FROM loans WHERE book_id = ? AND member_id = ? AND return_date IS NULL",
                (book_id, member_id)).fetchone()
            if same_book:
                raise ValueError("This member already has a copy of this book.")

            ready_preorders = conn.execute(
                """SELECT id, member_id FROM preorders WHERE book_id = ? AND status = 'ready'
                   ORDER BY preorder_date ASC, id ASC""", (book_id,)
            ).fetchall()
            if preorder_id is not None:
                reserved_for_member = conn.execute(
                    "SELECT 1 FROM preorders WHERE id = ? AND book_id = ? AND member_id = ? AND status = 'ready'",
                    (preorder_id, book_id, member_id),
                ).fetchone()
                if not reserved_for_member:
                    raise ValueError("This preorder is no longer ready for pickup.")
            elif conn.execute(
                    "SELECT copies_available FROM books WHERE id = ?", (book_id,)
                 ).fetchone()[0] - len(ready_preorders) <= 0:
                raise ValueError("Available copies are reserved for members in the preorder pickup queue.")

            # take one copy only if one is free (the WHERE protects against two users at once)
            taken = conn.execute(
                "UPDATE books SET copies_available = copies_available - 1 "
                "WHERE id = ? AND copies_available > 0", (book_id,))
            if taken.rowcount == 0:
                raise ValueError("No copies of this book are available.")

            due = today + timedelta(days=LOAN_DAYS)
            cursor = conn.execute(
                "INSERT INTO loans (book_id, member_id, issued_by, loan_date, due_date) "
                "VALUES (?, ?, ?, ?, ?)",
                (book_id, member_id, issued_by, today.isoformat(), due.isoformat()))
            if preorder_id is not None:
                changed = conn.execute(
                    """UPDATE preorders SET status = 'fulfilled', fulfilled_by = ?, fulfilled_date = ?
                       WHERE id = ? AND status = 'ready'""",
                    (issued_by, datetime.now().replace(microsecond=0).isoformat(sep=" "), preorder_id),
                )
                if changed.rowcount != 1:
                    raise ValueError("This preorder has already been processed.")
            return {"loan_id": cursor.lastrowid, "due_date": due.isoformat()}
    finally:
        conn.close()


def return_book(loan_id):
    """Record the return. Returns {"days_late", "fine"}."""
    conn = get_connection()
    try:
        with conn:
            loan = conn.execute(
                "SELECT book_id, due_date, return_date, fine_paid_amount FROM loans WHERE id = ?",
                (loan_id,)).fetchone()
            if loan is None:
                raise ValueError("This loan no longer exists.")
            if loan["return_date"]:
                raise ValueError("This book was already returned.")
            today = date.today().isoformat()
            conn.execute("UPDATE loans SET return_date = ? WHERE id = ?", (today, loan_id))
            conn.execute("UPDATE books SET copies_available = copies_available + 1 WHERE id = ?",
                         (loan["book_id"],))
            total_fine = round(calculate_fine(loan["due_date"], today), 2)
            result = {"days_late": days_overdue(loan["due_date"], today),
                      "fine": round(max(0, total_fine - float(loan["fine_paid_amount"] or 0)), 2)}
    finally:
        conn.close()
    from services.preorders import promote_preorders
    promote_preorders()
    return result


def mark_fine_paid(loan_id):
    """Record collection of a returned book's fine so the member can renew later."""
    conn = get_connection()
    try:
        with conn:
            loan = conn.execute(
                "SELECT due_date, return_date, fine_paid, fine_paid_amount FROM loans WHERE id = ?",
                (loan_id,)
            ).fetchone()
            if loan is None:
                raise ValueError("This loan no longer exists.")
            if not loan["return_date"]:
                raise ValueError("A fine can be marked paid after the book has been returned.")
            total = round(calculate_fine(loan["due_date"], loan["return_date"]), 2)
            amount = round(max(0, total - float(loan["fine_paid_amount"] or 0)), 2)
            if amount <= 0:
                raise ValueError("There is no fine to collect for this loan.")
            conn.execute(
                "UPDATE loans SET fine_paid_amount = ?, fine_paid = 1 WHERE id = ?",
                (total, loan_id),
            )
            return amount
    finally:
        conn.close()


# ---------------------------------------------------------------- listing
def get_loans(status="all", keyword="", member_id=None):
    """Loans as dicts: id, book, member, loan_date, due_date, return_date, days_late, fine, status.

    status: "active" (not returned) | "overdue" (not returned and late) | "returned" | "all"
    keyword: matches the book title or the member name
    member_id: only the loans of this member (used by a visitor's "My loans" screen)
    """
    today = date.today().isoformat()
    conditions, params = [], []
    if status == "active":
        conditions.append("l.return_date IS NULL")
    elif status == "overdue":
        conditions.append("l.return_date IS NULL AND l.due_date < ?")
        params.append(today)
    elif status == "returned":
        conditions.append("l.return_date IS NOT NULL")
    if member_id is not None:
        conditions.append("l.member_id = ?")
        params.append(member_id)
    keyword = (keyword or "").strip()
    if keyword:
        escaped = keyword.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append("(b.title LIKE ? ESCAPE '\\' OR m.name LIKE ? ESCAPE '\\')")
        params += [f"%{escaped}%", f"%{escaped}%"]

    sql = """
        SELECT l.id, b.title AS book, m.name AS member, l.loan_date, l.due_date, l.return_date,
               l.renewal_count, l.fine_paid, l.fine_paid_amount
        FROM loans l
        JOIN books b   ON b.id = l.book_id
        JOIN members m ON m.id = l.member_id
    """
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    # open loans first (most overdue on top), then the history (newest first)
    sql += (" ORDER BY (l.return_date IS NOT NULL), "
            "CASE WHEN l.return_date IS NULL THEN l.due_date END, l.loan_date DESC, l.id DESC")

    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()

    loans = []
    for row in rows:
        late = days_overdue(row["due_date"], row["return_date"])
        if row["return_date"]:
            state = "Returned"
        elif late > 0:
            state = "Overdue"
        else:
            state = "Borrowed"
        fine_total = round(late * FINE_PER_DAY, 2)
        fine_paid_amount = round(float(row["fine_paid_amount"] or 0), 2)
        fine = round(max(0, fine_total - fine_paid_amount), 2)
        loans.append({"id": row["id"], "book": row["book"], "member": row["member"],
                      "loan_date": row["loan_date"], "due_date": row["due_date"],
                      "return_date": row["return_date"], "days_late": late,
                      "fine": fine,
                      "fine_total": fine_total,
                      "fine_paid_amount": fine_paid_amount,
                      "fine_paid": fine <= 0,
                      "renewal_count": row["renewal_count"], "status": state})
    return loans


def get_active_loans():
    return get_loans("active")


def get_overdue_loans():
    return get_loans("overdue")


def get_member_summary(member_id):
    """Numbers for a visitor's "My loans" screen: total, borrowed now, overdue, fine so far."""
    everything = get_loans("all", member_id=member_id)
    open_loans = [loan for loan in everything if loan["status"] != "Returned"]
    overdue = [loan for loan in open_loans if loan["status"] == "Overdue"]
    return {"total": len(everything), "borrowed": len(open_loans), "overdue": len(overdue),
            "fine_due": sum(loan["fine"] for loan in everything)}
