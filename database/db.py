"""Database connection helpers. Every service file uses get_connection()."""
import sqlite3
import sys
from pathlib import Path
from datetime import date

from config import FINE_PER_DAY

if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
    SCHEMA_PATH = BUNDLE_DIR / "database" / "schema.sql"
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

DB_PATH = PROJECT_ROOT / "library.db"


def get_connection():
    """Open a connection. Rows can be read by column name: row["title"]."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")   # SQLite ignores FKs unless this is set
    return conn


def db_exists():
    return DB_PATH.exists()


def init_db(reset=False):
    """Create the tables from schema.sql. reset=True deletes the old database first."""
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    conn = get_connection()
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    _migrate_feature_columns(conn)
    conn.commit()
    conn.close()


def _migrate_feature_columns(conn):
    """Add feature fields and upgrade earlier schema versions in place."""
    loan_columns = {row["name"] for row in conn.execute("PRAGMA table_info(loans)")}
    if "renewal_count" not in loan_columns:
        conn.execute("ALTER TABLE loans ADD COLUMN renewal_count INTEGER NOT NULL DEFAULT 0")
    if "fine_paid" not in loan_columns:
        conn.execute("ALTER TABLE loans ADD COLUMN fine_paid INTEGER NOT NULL DEFAULT 0")
    if "fine_paid_amount" not in loan_columns:
        conn.execute("ALTER TABLE loans ADD COLUMN fine_paid_amount REAL NOT NULL DEFAULT 0")
        # Older versions only stored a yes/no flag. Preserve those full payments
        # as a monetary amount so partial payments can be supported safely.
        for row in conn.execute(
            "SELECT id, due_date, return_date FROM loans WHERE fine_paid = 1"
        ).fetchall():
            end = date.fromisoformat(row["return_date"]) if row["return_date"] else date.today()
            due = date.fromisoformat(row["due_date"])
            days_late = max(0, (end - due).days)
            paid_amount = round(days_late * FINE_PER_DAY, 2)
            conn.execute("UPDATE loans SET fine_paid_amount = ? WHERE id = ?",
                         (paid_amount, row["id"]))

    # Create zero-balance wallets for all members already in the database.
    conn.execute(
        "INSERT OR IGNORE INTO wallet_accounts (member_id, balance) SELECT id, 0 FROM members"
    )

    preorder = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='preorders'"
    ).fetchone()
    if preorder and "'ready'" not in (preorder["sql"] or ""):
        conn.execute("DROP INDEX IF EXISTS idx_preorders_queue")
        conn.execute("DROP INDEX IF EXISTS idx_preorders_one_waiting_per_member_book")
        conn.execute("ALTER TABLE preorders RENAME TO preorders_legacy")
        conn.execute(
            """CREATE TABLE preorders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                member_id INTEGER NOT NULL REFERENCES members(id),
                book_id INTEGER NOT NULL REFERENCES books(id),
                preorder_date TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'waiting'
                    CHECK (status IN ('waiting', 'ready', 'fulfilled', 'cancelled')),
                ready_date TEXT,
                fulfilled_by INTEGER REFERENCES users(id),
                fulfilled_date TEXT
            )"""
        )
        legacy_columns = {row["name"] for row in conn.execute("PRAGMA table_info(preorders_legacy)")}
        ready_date = "ready_date" if "ready_date" in legacy_columns else "NULL"
        conn.execute(
            f"""INSERT INTO preorders
                (id, member_id, book_id, preorder_date, status, ready_date, fulfilled_by, fulfilled_date)
                SELECT id, member_id, book_id, preorder_date, status, {ready_date}, fulfilled_by, fulfilled_date
                FROM preorders_legacy"""
        )
        conn.execute("DROP TABLE preorders_legacy")
    elif preorder:
        preorder_columns = {row["name"] for row in conn.execute("PRAGMA table_info(preorders)")}
        if "ready_date" not in preorder_columns:
            conn.execute("ALTER TABLE preorders ADD COLUMN ready_date TEXT")

    conn.execute("CREATE INDEX IF NOT EXISTS idx_preorders_queue ON preorders(status, preorder_date, id)")
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_preorders_one_waiting_per_member_book "
        "ON preorders(member_id, book_id) WHERE status IN ('waiting', 'ready')"
    )


def schema_is_current():
    """False when library.db was created by an older version of the project."""
    conn = get_connection()
    try:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(users)")]
    finally:
        conn.close()
    return "member_id" in columns