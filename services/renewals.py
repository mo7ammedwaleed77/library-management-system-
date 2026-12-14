"""Member-submitted loan renewals reviewed by library staff."""
from datetime import date, datetime, timedelta

from config import FINE_PER_DAY, MAX_RENEWALS_PER_LOAN, RENEWAL_DAYS
from database.db import get_connection
from services.loans import calculate_fine

PREORDER_BLOCK_MESSAGE = (
    "Sorry, this book has a preorder waiting for it, so the loan cannot be renewed. "
    "The preorder member has priority."
)


def _has_outstanding_fine(conn, member_id, today=None):
    today = today or date.today()
    rows = conn.execute(
        "SELECT due_date, return_date, fine_paid_amount FROM loans WHERE member_id = ?", (member_id,)
    ).fetchall()
    return any(
        calculate_fine(row["due_date"], row["return_date"] or today.isoformat())
        - float(row["fine_paid_amount"] or 0) > 0.005
        for row in rows
    )


def create_request(member_id, loan_id):
    """Create a pending renewal after checking loan ownership and eligibility."""
    conn = get_connection()
    try:
        with conn:
            loan = conn.execute(
                """SELECT l.id, l.book_id, l.due_date, l.return_date, l.renewal_count, b.title
                   FROM loans l JOIN books b ON b.id = l.book_id
                   WHERE l.id = ? AND l.member_id = ?""",
                (loan_id, member_id),
            ).fetchone()
            if loan is None or loan["return_date"]:
                raise ValueError("Only your active loans can be renewed.")
            if loan["renewal_count"] >= MAX_RENEWALS_PER_LOAN:
                raise ValueError(f"This loan has reached the limit of {MAX_RENEWALS_PER_LOAN} renewal(s).")
            if _has_outstanding_fine(conn, member_id):
                raise ValueError("Renewal requests are not allowed while you have an unpaid fine.")
            preorder = conn.execute(
                "SELECT 1 FROM preorders WHERE book_id = ? AND status IN ('waiting', 'ready') LIMIT 1",
                (loan["book_id"],),
            ).fetchone()
            if preorder:
                raise ValueError(PREORDER_BLOCK_MESSAGE)
            pending = conn.execute(
                "SELECT 1 FROM renewal_requests WHERE loan_id = ? AND status = 'pending'", (loan_id,)
            ).fetchone()
            if pending:
                raise ValueError("A renewal request for this loan is already waiting for staff review.")
            conn.execute(
                "INSERT INTO renewal_requests (loan_id, request_date) VALUES (?, ?)",
                (loan_id, datetime.now().replace(microsecond=0).isoformat(sep=" ")),
            )
    finally:
        conn.close()


def list_requests(member_id=None):
    sql = """SELECT r.id, r.loan_id, r.request_date, r.status, r.reviewed_by,
                    r.reviewed_date, r.decision_note, l.member_id, l.book_id,
                    l.due_date, l.return_date, l.renewal_count,
                    m.name AS member_name, b.title AS book_title,
                    EXISTS(SELECT 1 FROM preorders p WHERE p.book_id = l.book_id
                           AND p.status IN ('waiting', 'ready')) AS has_preorder,
                    (SELECT COUNT(*) FROM loans fine_loan
                     WHERE fine_loan.member_id = l.member_id
                       AND MAX(0, CAST(julianday(COALESCE(fine_loan.return_date, date('now', 'localtime'))) -
                                        julianday(fine_loan.due_date) AS INTEGER) * ? -
                               fine_loan.fine_paid_amount) > 0) AS has_fine
             FROM renewal_requests r
             JOIN loans l ON l.id = r.loan_id
             JOIN members m ON m.id = l.member_id
             JOIN books b ON b.id = l.book_id"""
    params = [FINE_PER_DAY]
    if member_id is not None:
        sql += " WHERE l.member_id = ?"
        params.append(member_id)
    sql += " ORDER BY CASE r.status WHEN 'pending' THEN 0 ELSE 1 END, r.request_date ASC, r.id ASC"
    conn = get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def decide_request(request_id, staff_user_id, decision):
    """Approve or reject; eligibility is rechecked at the moment of approval."""
    if decision not in ("accepted", "rejected"):
        raise ValueError("Invalid decision.")
    conn = get_connection()
    try:
        with conn:
            request = conn.execute(
                """SELECT r.*, l.member_id, l.book_id, l.due_date, l.return_date, l.renewal_count
                   FROM renewal_requests r JOIN loans l ON l.id = r.loan_id
                   WHERE r.id = ? AND r.status = 'pending'""", (request_id,)
            ).fetchone()
            if request is None:
                raise ValueError("This renewal request has already been reviewed or no longer exists.")

            final_status = decision
            note = "Your renewal request was declined."
            new_due_date = None
            if decision == "accepted":
                reason = None
                if request["return_date"]:
                    reason = "This book has already been returned; its renewal request was declined."
                elif request["renewal_count"] >= MAX_RENEWALS_PER_LOAN:
                    reason = f"The maximum of {MAX_RENEWALS_PER_LOAN} renewal(s) has been reached."
                elif _has_outstanding_fine(conn, request["member_id"]):
                    reason = "The member has an unpaid fine; the renewal request was declined."
                elif conn.execute(
                        "SELECT 1 FROM preorders WHERE book_id = ? AND status IN ('waiting', 'ready') LIMIT 1",
                        (request["book_id"],)
                     ).fetchone():
                    reason = PREORDER_BLOCK_MESSAGE

                if reason:
                    final_status = "rejected"
                    note = reason
                else:
                    new_due_date = (date.fromisoformat(request["due_date"]) + timedelta(days=RENEWAL_DAYS)).isoformat()
                    note = f"Renewal approved. New due date: {new_due_date}."
                    conn.execute(
                        "UPDATE loans SET due_date = ?, renewal_count = renewal_count + 1 WHERE id = ?",
                        (new_due_date, request["loan_id"]),
                    )

            reviewed_at = datetime.now().replace(microsecond=0).isoformat(sep=" ")
            conn.execute(
                """UPDATE renewal_requests SET status = ?, reviewed_by = ?, reviewed_date = ?, decision_note = ?
                   WHERE id = ? AND status = 'pending'""",
                (final_status, staff_user_id, reviewed_at, note, request_id),
            )
            return {"status": final_status, "note": note, "due_date": new_due_date}
    finally:
        conn.close()
