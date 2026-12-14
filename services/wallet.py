"""Member wallets, balance top-ups and partial fine payments."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from database.db import get_connection
from services.loans import calculate_fine

_CENT = Decimal("0.01")


def _amount(value, field="Amount"):
    """Parse a positive monetary amount with at most two decimal places."""
    try:
        amount = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, AttributeError):
        raise ValueError(f"{field} must be a valid number.") from None
    if not amount.is_finite() or amount <= 0:
        raise ValueError(f"{field} must be greater than zero.")
    if amount != amount.quantize(_CENT, rounding=ROUND_HALF_UP):
        raise ValueError(f"{field} can have no more than two decimal places.")
    return amount.quantize(_CENT)


def _ensure_wallet(conn, member_id):
    member = conn.execute("SELECT 1 FROM members WHERE id = ?", (member_id,)).fetchone()
    if member is None:
        raise ValueError("This member account no longer exists.")
    conn.execute("INSERT OR IGNORE INTO wallet_accounts (member_id, balance) VALUES (?, 0)",
                 (member_id,))


def get_wallet(member_id):
    """Return the member's wallet balance, creating a zero-balance wallet if needed."""
    conn = get_connection()
    try:
        with conn:
            _ensure_wallet(conn, member_id)
            row = conn.execute(
                "SELECT balance, created_at, updated_at FROM wallet_accounts WHERE member_id = ?",
                (member_id,),
            ).fetchone()
            return {"member_id": member_id, "balance": round(float(row["balance"]), 2),
                    "created_at": row["created_at"], "updated_at": row["updated_at"]}
    finally:
        conn.close()


def deposit(member_id, amount):
    """Add a member-chosen amount to the in-app wallet and record the transaction."""
    amount = _amount(amount, "Deposit amount")
    conn = get_connection()
    try:
        with conn:
            _ensure_wallet(conn, member_id)
            conn.execute(
                "UPDATE wallet_accounts SET balance = ROUND(balance + ?, 2), "
                "updated_at = datetime('now', 'localtime') WHERE member_id = ?",
                (float(amount), member_id),
            )
            conn.execute(
                "INSERT INTO wallet_transactions (member_id, transaction_type, amount, note) "
                "VALUES (?, 'top_up', ?, 'Wallet top-up')",
                (member_id, float(amount)),
            )
            balance = conn.execute(
                "SELECT balance FROM wallet_accounts WHERE member_id = ?", (member_id,)
            ).fetchone()["balance"]
            return {"deposited": float(amount), "balance": round(float(balance), 2)}
    finally:
        conn.close()


def pay_fine(member_id, loan_id, amount):
    """Pay any positive portion of one of the member's outstanding fines.

    The wallet, loan's paid amount and transaction ledger are changed together
    in one transaction. The caller can never pay another member's fine.
    """
    amount = _amount(amount, "Payment amount")
    conn = get_connection()
    try:
        with conn:
            loan = conn.execute(
                """SELECT id, member_id, due_date, return_date, fine_paid_amount
                   FROM loans WHERE id = ? AND member_id = ?""",
                (loan_id, member_id),
            ).fetchone()
            if loan is None:
                raise ValueError("This fine does not belong to your account.")

            fine_total = Decimal(str(round(calculate_fine(loan["due_date"], loan["return_date"]), 2)))
            already_paid = Decimal(str(round(float(loan["fine_paid_amount"] or 0), 2)))
            outstanding = max(Decimal("0.00"), fine_total - already_paid).quantize(_CENT)
            if outstanding <= 0:
                raise ValueError("This loan has no outstanding fine.")
            if amount > outstanding:
                raise ValueError(f"Payment cannot exceed the outstanding fine ({outstanding:.2f}).")

            _ensure_wallet(conn, member_id)
            wallet = conn.execute(
                "SELECT balance FROM wallet_accounts WHERE member_id = ?", (member_id,)
            ).fetchone()
            balance = Decimal(str(round(float(wallet["balance"]), 2)))
            if amount > balance:
                raise ValueError(f"Insufficient wallet balance. Available: {balance:.2f}.")

            new_paid = (already_paid + amount).quantize(_CENT)
            new_outstanding = max(Decimal("0.00"), fine_total - new_paid).quantize(_CENT)
            conn.execute(
                "UPDATE wallet_accounts SET balance = ROUND(balance - ?, 2), "
                "updated_at = datetime('now', 'localtime') WHERE member_id = ?",
                (float(amount), member_id),
            )
            conn.execute(
                "UPDATE loans SET fine_paid_amount = ?, fine_paid = ? WHERE id = ? AND member_id = ?",
                (float(new_paid), 1 if new_outstanding == 0 else 0, loan_id, member_id),
            )
            conn.execute(
                """INSERT INTO wallet_transactions
                   (member_id, transaction_type, amount, loan_id, note)
                   VALUES (?, 'fine_payment', ?, ?, 'Fine payment from member wallet')""",
                (member_id, float(amount), loan_id),
            )
            new_balance = conn.execute(
                "SELECT balance FROM wallet_accounts WHERE member_id = ?", (member_id,)
            ).fetchone()["balance"]
            return {"paid": float(amount), "remaining_fine": float(new_outstanding),
                    "balance": round(float(new_balance), 2)}
    finally:
        conn.close()


def list_transactions(member_id, limit=50):
    """Return recent wallet activity for this member only."""
    conn = get_connection()
    try:
        with conn:
            _ensure_wallet(conn, member_id)
            return conn.execute(
                """SELECT t.id, t.transaction_type, t.amount, t.loan_id, t.note, t.created_at,
                          b.title AS book_title
                   FROM wallet_transactions t
                   LEFT JOIN loans l ON l.id = t.loan_id
                   LEFT JOIN books b ON b.id = l.book_id
                   WHERE t.member_id = ?
                   ORDER BY t.created_at DESC, t.id DESC LIMIT ?""",
                (member_id, max(1, min(int(limit), 200))),
            ).fetchall()
    finally:
        conn.close()
