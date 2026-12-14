# Library Management System

A desktop application that helps a small-to-medium library replace paper records and spreadsheets. It manages books and members, tracks borrowing and overdue loans, handles in-app member wallets, borrow requests, loan renewals and FIFO preorders, and turns the loan history into useful reports.

Built with **Python 3.11+**, **Tkinter** and **SQLite** using only Python's standard library (zero external dependencies) as the **Introduction to Information Systems** course project (2026/2027).

**Repository:** [https://github.com/mo7ammedwaleed77/library-management-system-](https://github.com/mo7ammedwaleed77/library-management-system-)

---

## Table of Contents

1. [Features](#features)
2. [Tech Stack](#tech-stack)
3. [Getting Started](#getting-started)
4. [Default Accounts](#default-accounts)
5. [Project Structure](#project-structure)
6. [Database Design](#database-design)
7. [Sample Data](#sample-data)
8. [Configuration](#configuration)
9. [Testing](#testing)
10. [Security](#security)
11. [Team](#team)
12. [AI Tools Usage](#ai-tools-usage)

---

## Features

| # | Feature | What it does |
|---|---|---|
| 1 | **Book management** | Add, edit, delete and view books linked to an author and a category, with total and available copies. Books with loan records cannot be deleted |
| 2 | **Member management** | Register library members, edit their contact details, see active loans and wallet balances, and protect members with loan history or positive wallet balance from deletion |
| 3 | **Borrowing and returns** | Issue a book to a member for `14` days, record its return, and update available copies automatically. Rules: a free copy must exist, a member cannot take the same book twice, cannot hold more than `5` books, and cannot borrow while having an overdue book |
| 4 | **Overdue tracking and fines** | Detect late books, count the days overdue and calculate the fine (`2.0 EGP` per day); returning a late book records the fine to collect or settle via the member wallet |
| 5 | **Member wallet and fine payments** | Each member receives an automatically initialized wallet (`trg_members_create_wallet`), can deposit funds, view wallet activity and pay any portion of an outstanding fine (full or partial installments) with every transaction logged |
| 6 | **Book borrow requests** | Visitors request a book and quantity from the catalogue; librarians/admins review requests and accept or reject them. Accepted requests create loans and update available copies; decided requests remain visible with a live `24-hour` countdown before automatic deletion |
| 7 | **Loan renewal requests** | Visitors can request a one-time `14-day` extension on an active, non-overdue loan provided no unpaid fines or waiting preorder queue exist on that book |
| 8 | **FIFO preorder queue** | When all copies of a book are borrowed or reserved, visitors join a First-In-First-Out waiting queue; returned copies are held automatically for `3` days for the next visitor in line |
| 9 | **Search and filtering** | Books: live search by title or author while typing, plus category and availability filters. Members: search by name, phone or email. Loans & Requests: filter by status and search by book or member |
| 10 | **Reports and statistics** | Four analytical SQL reports (*Most borrowed books*, *Overdue books*, *Loans per month*, *Books per category*) and a real-time Dashboard |
| 11 | **CSV export** | Books, members and every report can be exported to a CSV file that opens in Excel |
| 12 | **Validation and error handling** | Required fields, number ranges, email and phone format, duplicate checks, and clear messages instead of crashes |

### Roles

| Action | Administrator (`admin`) | Librarian (`librarian`) | Visitor (`member`) |
|---|:---:|:---:|:---:|
| Dashboard & KPIs | Yes | Yes | No |
| Search the books (catalogue) | Yes | Yes | Yes (read-only) |
| Add and edit books and members | Yes | Yes | No |
| Borrow and return books | Yes | Yes | No (done at the desk) |
| See own loans, due dates and fines | No | No | Yes |
| View wallet and add money | No | No | Yes |
| Pay own fines (full or partially) from wallet | No | No | Yes |
| Submit book requests and track status | No | No | Yes |
| Review and accept/reject book requests | Yes | Yes | No |
| Request loan extension (14-day renewal) | No | No | Yes |
| Approve/reject loan renewal requests | Yes | Yes | No |
| Join FIFO preorder queue for out-of-stock books | No | No | Yes |
| Complete preorder desk pickup | Yes | Yes | No |
| Delete books and members | Yes | No | No |
| Reports and statistics | Yes | No | No |
| User management | Yes | No | No |
| Change own password | Yes | Yes | Yes |

A **visitor** creates an account via **Create an account** on the login screen, which registers them as a library member and initializes their wallet automatically. Staff accounts are created only by an administrator.

---

## Tech Stack

| Technology | Role in the project |
|---|---|
| **Python 3.11+** | Core application logic, layered business services, validation, data processing and reports |
| **Tkinter / ttk** | Desktop graphical user interface with a custom navy, gold and ivory theme |
| **sqlite3** | Embedded relational database (`11` tables, automatic trigger, partial unique indexes) using parameterized `?` queries against SQL injection |
| **hashlib / hmac** | Password hashing with PBKDF2-SHA256 (`100,000` iterations), a random per-user salt, and constant-time comparison |
| **datetime / decimal** | Due dates, overdue detection, 24-hour request cleanup, 3-day preorder holds and exact currency arithmetic |
| **csv** | Exporting books, members and analytical reports to CSV files |
| **unittest** | `66` automated unit tests executed against isolated temporary SQLite databases |

No external packages are required. Everything comes with a standard Python installation.

---

## Getting Started

### Requirements

- Python **3.11 or newer** (download from [python.org](https://www.python.org/downloads/) and tick *Add Python to PATH* on Windows)
- Tkinter (included with Python on Windows and macOS; on Linux run `sudo apt install python3-tk`)

Check your installation:

```bash
python --version
python -m tkinter        # should open a small test window
```

### Run the application

```bash
git clone https://github.com/mo7ammedwaleed77/library-management-system-.git
cd library-management-system-
python main.py
```

On the first run, if `library.db` does not exist, it is created automatically and filled with sample data.

> On Windows you can also use `py main.py`. On macOS and Linux use `python3 main.py`.

### Reset the database

To rebuild the database from scratch with fresh sample data:

```bash
python -m database.seed_data
```

**Warning:** this deletes and recreates `library.db`.

---

### Build Standalone Executable (Windows Deployment)

To package the application into a standalone Windows executable (`LibrarySystem.exe`) that runs without a Python installation, install **PyInstaller** and run:

```bash
pip install pyinstaller
python -m PyInstaller --noconsole --name LibrarySystem --add-data "database/schema.sql;database" main.py
```

The generated executable will be available inside `dist/LibrarySystem/LibrarySystem.exe`.

---

## Default Accounts

| Role | Username | Password | Access |
|---|---|---|---|
| **Administrator** | `admin` | `admin123` | Full system access: dashboard, books, members, loans, requests, preorders, renewals, reports, user management and deleting records |
| **Librarian** | `librarian` | `lib123` | Daily desk operations: dashboard, books, members, loans & returns, borrow requests, preorders and renewal requests |
| **Visitor** | `visitor` | `visitor123` | Read-only catalogue, *My loans*, *My wallet & fines*, *My requests*, *My preorders* and *My renewal requests* |

A new visitor can also click **Create an account** on the login screen.

---

## Project Structure

The codebase follows a clean three-layer architecture. GUI screens never write SQL directly; they call functions from `services`, and only `services` interact with the database.

```text
library-management-system-/
├── main.py                       # Entry point: creates the window, initializes schema, switches screens
├── config.py                     # Business rules (14-day loan, 2 EGP/day fine, 5-book cap, hold windows)
├── requirements.txt
├── library.db                    # Pre-seeded SQLite database
│
├── database/                     # Data layer
│   ├── schema.sql                #   11-table DDL, CHECK constraints, indexes & wallet trigger
│   ├── db.py                     #   Connection helper & automatic schema migration
│   └── seed_data.py              #   Sample dataset generator (50 books, 20 members, 100 loans)
│
├── services/                     # Business logic + parameterized SQL queries
│   ├── auth.py                   #   Password hashing, login, visitor sign up, user accounts
│   ├── books.py                  #   Book search, filters, add, edit, delete
│   ├── members.py                #   Member search, add, edit, delete & balance guards
│   ├── loans.py                  #   Borrowing rules, returns, overdue detection & fines
│   ├── wallet.py                 #   Member wallet balances, top-ups & partial/full fine payments
│   ├── requests.py               #   Visitor borrow requests & 24-hour post-decision cleanup
│   ├── renewals.py               #   Single-extension 14-day loan renewal workflow
│   ├── preorders.py              #   FIFO preorder waiting queue & 3-day pickup holds
│   ├── reports.py                #   Four analytical SQL reports
│   ├── dashboard.py              #   Dashboard KPI metrics & recent activity
│   ├── validators.py             #   Reusable input validation rules
│   └── export.py                 #   CSV export utility
│
├── gui/                          # Presentation layer (Tkinter & ttk)
│   ├── theme.py                  #   Colors, fonts and ttk styles (Navy & Gold)
│   ├── widgets.py                #   Reusable components (Page, DataTable, StatCard...)
│   ├── dialogs.py                #   Modal pop-up forms for adding / editing records
│   ├── login.py                  #   Login & visitor self-registration screen
│   ├── main_window.py            #   Sidebar navigation and role-based menu
│   ├── dashboard_frame.py
│   ├── books_frame.py
│   ├── members_frame.py
│   ├── loans_frame.py
│   ├── my_loans_frame.py         #   Visitor's personal loans
│   ├── wallet_frame.py           #   Visitor's wallet, fine settlement & transaction ledger
│   ├── requests_frame.py         #   Staff borrow request review screen
│   ├── my_requests_frame.py      #   Visitor's borrow request tracker
│   ├── renewal_requests_frame.py #   Staff loan renewal review screen
│   ├── my_renewals_frame.py      #   Visitor's renewal request tracker
│   ├── preorders_frame.py        #   Staff FIFO preorder pickup management
│   ├── my_preorders_frame.py     #   Visitor's preorder queue status
│   ├── reports_frame.py
│   └── users_frame.py            #   User accounts management (admin only)
│
├── tests/
│   └── test_services.py          # 66 automated unit tests on isolated temporary databases
│
└── docs/
    ├── README.md                 # Index of the documents folder
    ├── Project_Documentation.pdf # Final project documentation (PDF)
    ├── AI_usage.md               # Team and per-member AI tools usage log
    └── ERD/                      # ERD.png + erd.dbml (editable DBML source)
```

---

## Database Design

Eleven normalized relational tables and one automatic trigger (`trg_members_create_wallet`). Calendar dates are stored as ISO text (`YYYY-MM-DD`) and timestamps as `YYYY-MM-DD HH:MM:SS`.

| Table | Purpose | Key columns |
|---|---|---|
| `users` | Login accounts | `id` (PK), `username` (unique), `password_hash`, `full_name`, `role` (`admin` / `librarian` / `member`), `member_id` (FK, unique, visitors only) |
| `members` | Library members | `id` (PK), `name`, `phone`, `email` (unique), `join_date` |
| `categories` | Book categories | `id` (PK), `name` (unique) |
| `authors` | Book authors | `id` (PK), `name` (unique) |
| `books` | The catalogue | `id` (PK), `title`, `author_id` (FK), `category_id` (FK), `publish_year`, `copies_total`, `copies_available` |
| `loans` | Borrowing records | `id` (PK), `book_id` (FK), `member_id` (FK), `issued_by` (FK), `loan_date`, `due_date`, `return_date`, `renewal_count`, `fine_paid`, `fine_paid_amount` |
| `wallet_accounts` | Member wallet balances | `member_id` (PK, FK), `balance` (`>= 0`), `created_at`, `updated_at` |
| `wallet_transactions` | Wallet financial ledger | `id` (PK), `member_id` (FK), `transaction_type` (`top_up` / `fine_payment`), `amount`, `loan_id` (FK), `note`, `created_at` |
| `book_requests` | Visitor borrow requests | `id` (PK), `member_id` (FK), `book_id` (FK), `quantity`, `request_date`, `status` (`pending` / `accepted` / `rejected`), `reviewed_by` (FK), `reviewed_date` |
| `preorders` | FIFO reservation queue | `id` (PK), `member_id` (FK), `book_id` (FK), `preorder_date`, `status` (`waiting` / `ready` / `fulfilled` / `cancelled`), `ready_date`, `fulfilled_by` (FK), `fulfilled_date` |
| `renewal_requests` | Loan extension requests | `id` (PK), `loan_id` (FK), `request_date`, `status` (`pending` / `accepted` / `rejected`), `reviewed_by` (FK), `reviewed_date`, `decision_note` |

### Relationships & Integrity Rules

| Relationship | Type | Foreign key |
|---|---|---|
| One author has many books | 1 : N | `books.author_id` → `authors.id` |
| One category has many books | 1 : N | `books.category_id` → `categories.id` |
| One book has many loans, requests & preorders | 1 : N | `loans` / `book_requests` / `preorders.book_id` → `books.id` |
| One member has many loans, requests & preorders | 1 : N | `loans` / `book_requests` / `preorders.member_id` → `members.id` |
| One member has at most one login account | 1 : 1 | `users.member_id` → `members.id` |
| One member owns one wallet account | 1 : 1 | `wallet_accounts.member_id` → `members.id` |
| One member has many wallet transactions | 1 : N | `wallet_transactions.member_id` → `members.id` |
| One loan has many renewal requests & fine payments | 1 : N | `renewal_requests` / `wallet_transactions.loan_id` → `loans.id` |
| One staff user issues loans & reviews requests | 1 : N | `loans.issued_by`, `*.reviewed_by`, `preorders.fulfilled_by` → `users.id` |

- `PRAGMA foreign_keys = ON` is enforced on every SQLite connection.
- `CHECK ((role = 'member') = (member_id IS NOT NULL))` ensures visitor accounts are always linked to a member while staff accounts never are.
- `copies_available` stays between `0` and `copies_total`, `wallet_accounts.balance >= 0`, and `renewal_count <= 1`.
- Partial unique indexes prevent duplicate active preorders per `(member_id, book_id)` and duplicate pending renewal requests per `loan_id`.

![Entity Relationship Diagram](docs/ERD/ERD.png)

The editable ERD source is in [`docs/ERD/erd.dbml`](docs/ERD/erd.dbml); paste it into [dbdiagram.io](https://dbdiagram.io) to edit or re-export the diagram.

---

## Sample Data

The pre-seeded database lets every feature, search and report be tested immediately:

- **50** books across 7 categories (*Fiction*, *Science*, *Technology*, *History*, *Self-Development*, *Philosophy*, *Children*)
- **20** members with automatically initialized wallet accounts
- **100** loans: 85 returned, 7 currently borrowed and 8 overdue (generated with relative dates so overdue calculations are always current)
- Sample borrow requests, renewal requests and FIFO preorders
- **3** default user accounts: administrator, librarian and visitor (see [Default Accounts](#default-accounts))

---

## Configuration

Business settings live in [`config.py`](config.py):

| Setting | Default | Meaning |
|---|---|---|
| `LOAN_DAYS` | `14` | Days a book can be borrowed |
| `FINE_PER_DAY` | `2.0` | Fine for each overdue day |
| `CURRENCY` | `EGP` | Currency shown next to fines and wallet balances |
| `MAX_ACTIVE_LOANS_PER_MEMBER` | `5` | Most books one member can hold at the same time |
| `MAX_RENEWALS_PER_LOAN` | `1` | Maximum times a loan can be extended |
| `RENEWAL_DAYS` | `14` | Extra days added upon renewal approval |
| `PREORDER_HOLD_DAYS` | `3` | Days a returned copy is held for the next visitor in the preorder queue |
| `REQUEST_DECISION_RETENTION_HOURS` | `24` | Hours a decided borrow request stays visible before auto-deletion |
| `MIN_PASSWORD_LENGTH` | `6` | Shortest password accepted for new users |
| `ALLOW_SIGN_UP` | `True` | Shows the "Create an account" button for visitors |
| `APP_TITLE` | `Library Management System` | Window title |

---

## Testing

The business logic (login, books, members, loans, wallet, requests, renewals, preorders, fines, reports and CSV export) is covered by **66 automated unit tests**. They run on isolated temporary copies of the database, so `library.db` is never modified:

```bash
python -m unittest discover -s tests -v
```

---

## Security

- Passwords are **never stored in plain text**. Each password is hashed with PBKDF2-SHA256 (`100,000` iterations) and a random 16-byte per-user salt, then verified with constant-time comparison (`hmac.compare_digest`).
- All SQL queries use **parameter placeholders** (`?`), preventing SQL injection.
- Foreign keys and `CHECK` constraints are enforced on every connection.
- Admin-only screens and actions (reports, user management, deleting records) are strictly restricted by role.
- Visitors are identified by their authenticated session (`member_id`), ensuring they can only view and manage their own loans, wallet, requests, renewals and preorders.
- All user input is validated before reaching the database.

---

## Team

| # | Name | Section | Responsibility |
|---|---|---|---|
| 1 | **Raheem eddine Ahmed Elsisy** | 1 | Database design (11 tables & trigger), sample data, ERD, theme, reusable widgets and forms (`schema.sql`, `db.py`, `seed_data.py`, `theme.py`, `widgets.py`, `dialogs.py`) |
| 2 | **Mohamed Waleed Saeed Tawfik** | 2 | Authentication, roles, user management, input validation, main window & member wallet (`auth.py`, `wallet.py`, `validators.py`, `login.py`, `main_window.py`, `wallet_frame.py`, `users_frame.py`, `main.py`) |
| 3 | **Ahmed Mostafa Hassan Abdallah** | 1 | Books module (CRUD, search & filtering), visitor borrow requests & FIFO preorder queue (`books.py`, `requests.py`, `preorders.py`, `books_frame.py`, `requests_frame.py`, `my_requests_frame.py`, `preorders_frame.py`, `my_preorders_frame.py`) |
| 4 | **Seif eldeen mamdouh tolba** | 1 | Members, borrowing & returns, overdue & fines, and loan renewals (`members.py`, `loans.py`, `renewals.py`, `members_frame.py`, `loans_frame.py`, `renewal_requests_frame.py`, `my_loans_frame.py`, `my_renewals_frame.py`) |
| 5 | **Salah Ahmed Mohamed El-Hosseiny** | 1 | Reports, dashboard, CSV export, 66 automated tests, documentation and GitHub repository (`reports.py`, `dashboard.py`, `export.py`, `reports_frame.py`, `dashboard_frame.py`, `test_services.py`, `README.md`, `docs/`) |

---

## AI Tools Usage

AI tools (**Claude** by Anthropic and **Gemini**) were used as learning, architecture, testing and documentation assistants. Every team member understands and can explain the code of their assigned component. Detailed team and per-member logs are documented in [`docs/AI_usage.md`](docs/AI_usage.md).

---

_Introduction to Information Systems — Course Project, Academic Year 2026/2027 (Eng. Taha Talaat)._