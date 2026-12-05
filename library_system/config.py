"""Global settings shared by all modules. Change values here, not inside the code."""

APP_TITLE = "Library Management System"

# --- borrowing rules ---
LOAN_DAYS = 14                    # how many days a book can be borrowed
FINE_PER_DAY = 2.0                # fine for each overdue day
CURRENCY = "EGP"
MAX_ACTIVE_LOANS_PER_MEMBER = 5   # a member cannot hold more books than this at once

# --- accounts ---
MIN_PASSWORD_LENGTH = 6
