# AI Tools Usage (mandatory deliverable)

AI tools were used as learning and coding assistants. Each member is responsible for understanding and being able to explain the code of his or her own component.

## Team-level usage

| AI tool | Project component | Type of assistance |
| --- | --- | --- |
| Claude (Anthropic) | Project planning | Suggested the project structure, the three-layer architecture and the division of tasks between the five members |
| Claude (Anthropic) | Database design | Helped design the eleven relational tables, `CHECK` constraints, indexes and `trg_members_create_wallet` trigger in `schema.sql` and `seed_data.py` |
| Claude (Anthropic) | Project skeleton & UI | Provided the starting module structure, custom navy-and-gold Tkinter theme, reusable widgets and role-based sidebar layout |
| Claude (Anthropic) | Authentication & Wallet | Assisted with PBKDF2-SHA256 salted password hashing, role-based login, visitor self-registration and the member wallet ledger |
| Claude (Anthropic) | Core & Extended Features | Helped structure search/filters, book & member CRUD, borrowing/returns/fines, borrow requests, loan renewals, FIFO preorders, SQL reports and CSV export |
| Claude (Anthropic) | Validation and tests | Assisted with input validation rules and the 66 automated `unittest` cases covering the services layer |
| Gemini | Documentation | Helped organize and verify `README.md`, `Project_Documentation.pdf`, `AI_usage.md` and the 11-table ERD |

## Per-member usage

| Team member | AI tool | Project component / file | Type of assistance | Did you understand and modify the result? |
| --- | --- | --- | --- | --- |
| Raheem eddine Ahmed Elsisy | Claude (Anthropic) | `database/schema.sql`, `database/db.py`, `database/seed_data.py`, `gui/theme.py`, `gui/widgets.py`, `gui/dialogs.py`, `docs/ERD/erd.dbml` | Explained normalized 11-table schema design, `CHECK` constraints, automatic wallet trigger, schema migration checks and custom `ttk` styling | Yes, I verified all foreign keys and constraints in DB Browser, adjusted seed data dates to stay relative to today and built the ERD |
| Mohamed Waleed Saeed Tawfik | Claude (Anthropic) | `services/auth.py`, `services/wallet.py`, `services/validators.py`, `gui/login.py`, `gui/main_window.py`, `gui/wallet_frame.py`, `gui/users_frame.py`, `main.py` | Explained PBKDF2-SHA256 salting and `hmac.compare_digest`, structured role-based sidebar routing and drafted initial wallet top-up/fine-payment logic | Yes, I reviewed every function, refined partial/full fine payment checks and input validation rules and tested all login and wallet flows |
| Ahmed Mostafa Hassan Abdallah | Claude (Anthropic) | `services/books.py`, `services/requests.py`, `services/preorders.py`, `gui/books_frame.py`, `gui/requests_frame.py`, `gui/my_requests_frame.py`, `gui/preorders_frame.py`, `gui/my_preorders_frame.py` | Explained parameterized `LIKE` search queries, book deletion guards, 24-hour request decision timers and FIFO queue ordering with 3-day pickup hold windows | Yes, I refined live search filters, enforced active-loan and preorder deletion checks and tested request approvals and queue promotion |
| Seif eldeen mamdouh tolba | Claude (Anthropic) | `services/members.py`, `services/loans.py`, `services/renewals.py`, `gui/members_frame.py`, `gui/loans_frame.py`, `gui/renewal_requests_frame.py`, `gui/my_loans_frame.py`, `gui/my_renewals_frame.py` | Explained transactional copy counting, overdue fine calculation (2 EGP/day) and single-extension renewal validation | Yes, I customized borrowing eligibility guards (5-book cap, overdue block, preorder protection) and tested both staff and visitor screens |
| Salah Ahmed Mohamed El-Hosseiny | Claude (Anthropic) & Gemini | `services/reports.py`, `services/dashboard.py`, `services/export.py`, `gui/reports_frame.py`, `gui/dashboard_frame.py`, `tests/test_services.py`, `README.md`, `docs/Project_Documentation.pdf` | Helped write SQL `GROUP BY` / `strftime` aggregation queries, CSV export helpers, isolated `unittest` fixtures and project documentation | Yes, I verified all four report queries, expanded the test suite to 66 passing tests and aligned all documentation with the final codebase |
