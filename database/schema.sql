-- ============================================================
-- Library Management System - Database Schema (SQLite)
-- Owner: Person 1.  Any change here must be announced to the team.
-- Dates use ISO text: 'YYYY-MM-DD'; request and pickup timestamps use 'YYYY-MM-DD HH:MM:SS'.
-- ============================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    phone     TEXT,
    email     TEXT UNIQUE,
    join_date TEXT NOT NULL DEFAULT (date('now'))
);

-- Three kinds of accounts:
--   admin / librarian : staff, member_id stays empty
--   member            : a visitor who signed up; linked to his own row in `members`
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,                       -- never plain text
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'librarian', 'member')),
    member_id     INTEGER UNIQUE REFERENCES members(id),
    CHECK ((role = 'member') = (member_id IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS authors (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    title            TEXT NOT NULL,
    author_id        INTEGER NOT NULL REFERENCES authors(id),
    category_id      INTEGER NOT NULL REFERENCES categories(id),
    publish_year     INTEGER,
    copies_total     INTEGER NOT NULL DEFAULT 1 CHECK (copies_total >= 1),
    copies_available INTEGER NOT NULL DEFAULT 1,
    CHECK (copies_available BETWEEN 0 AND copies_total)
);

CREATE TABLE IF NOT EXISTS loans (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL REFERENCES books(id),
    member_id   INTEGER NOT NULL REFERENCES members(id),
    issued_by   INTEGER NOT NULL REFERENCES users(id),  -- librarian who made the loan
    loan_date   TEXT NOT NULL,
    due_date    TEXT NOT NULL,
    return_date TEXT,                                   -- NULL = still borrowed
    renewal_count INTEGER NOT NULL DEFAULT 0 CHECK (renewal_count >= 0),
    fine_paid   INTEGER NOT NULL DEFAULT 0 CHECK (fine_paid IN (0, 1)),
    fine_paid_amount REAL NOT NULL DEFAULT 0 CHECK (fine_paid_amount >= 0)
);

CREATE INDEX IF NOT EXISTS idx_books_title   ON books(title);
CREATE INDEX IF NOT EXISTS idx_loans_book    ON loans(book_id);
CREATE INDEX IF NOT EXISTS idx_loans_member  ON loans(member_id);
CREATE INDEX IF NOT EXISTS idx_loans_return  ON loans(return_date);

-- Each member has an in-app wallet. Wallet transactions keep an auditable
-- record of top-ups and fine payments; this is an internal balance, not a
-- connection to a bank or payment gateway.
CREATE TABLE IF NOT EXISTS wallet_accounts (
    member_id  INTEGER PRIMARY KEY REFERENCES members(id) ON DELETE CASCADE,
    balance    REAL NOT NULL DEFAULT 0 CHECK (balance >= 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS wallet_transactions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id        INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('top_up', 'fine_payment')),
    amount           REAL NOT NULL CHECK (amount > 0),
    loan_id          INTEGER REFERENCES loans(id) ON DELETE SET NULL,
    note             TEXT,
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_wallet_transactions_member
    ON wallet_transactions(member_id, created_at DESC, id DESC);

-- Automatically create a wallet whenever a member is registered or added.
CREATE TRIGGER IF NOT EXISTS trg_members_create_wallet
AFTER INSERT ON members
BEGIN
    INSERT OR IGNORE INTO wallet_accounts (member_id, balance) VALUES (NEW.id, 0);
END;

-- Requests submitted by members and reviewed by staff.
CREATE TABLE IF NOT EXISTS book_requests (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id     INTEGER NOT NULL REFERENCES members(id),
    book_id       INTEGER NOT NULL REFERENCES books(id),
    quantity      INTEGER NOT NULL CHECK (quantity >= 1),
    request_date  TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'rejected')),
    reviewed_by   INTEGER REFERENCES users(id),
    reviewed_date TEXT
);
CREATE INDEX IF NOT EXISTS idx_book_requests_member ON book_requests(member_id);
CREATE INDEX IF NOT EXISTS idx_book_requests_status ON book_requests(status);

-- Preorders are a FIFO queue for books with no free copies. Keep the full
-- timestamp so staff can see and enforce who joined the queue first.
CREATE TABLE IF NOT EXISTS preorders (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    member_id     INTEGER NOT NULL REFERENCES members(id),
    book_id       INTEGER NOT NULL REFERENCES books(id),
    preorder_date TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%S', 'now', 'localtime')),
    status        TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'ready', 'fulfilled', 'cancelled')),
    ready_date    TEXT,
    fulfilled_by  INTEGER REFERENCES users(id),
    fulfilled_date TEXT
);
CREATE INDEX IF NOT EXISTS idx_preorders_queue ON preorders(status, preorder_date, id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_preorders_one_waiting_per_member_book
    ON preorders(member_id, book_id) WHERE status IN ('waiting', 'ready');

-- Members ask for renewals; only staff can approve or reject them.
CREATE TABLE IF NOT EXISTS renewal_requests (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    loan_id       INTEGER NOT NULL REFERENCES loans(id),
    request_date  TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'rejected')),
    reviewed_by   INTEGER REFERENCES users(id),
    reviewed_date TEXT,
    decision_note TEXT
);
CREATE INDEX IF NOT EXISTS idx_renewal_requests_status ON renewal_requests(status, request_date);
CREATE UNIQUE INDEX IF NOT EXISTS idx_renewal_request_one_pending_per_loan
    ON renewal_requests(loan_id) WHERE status = 'pending';
