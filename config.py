"""Global settings shared by all modules. Change values here, not inside the code."""

APP_TITLE = "Library Management System"

# --- borrowing rules ---
LOAN_DAYS = 14                    # how many days a book can be borrowed
FINE_PER_DAY = 2.0                # fine for each overdue day
CURRENCY = "EGP"
MAX_ACTIVE_LOANS_PER_MEMBER = 5   # a member cannot hold more books than this at once
MAX_RENEWALS_PER_LOAN = 1         # maximum approved renewals for each loan
RENEWAL_DAYS = LOAN_DAYS          # days added to the due date when a renewal is approved
PREORDER_PICKUP_DAYS = 3          # days a member has to collect a reserved preorder

# --- accounts ---
MIN_PASSWORD_LENGTH = 6

# --- visitors ---
ALLOW_SIGN_UP = True              # False hides "Create an account": the librarian registers members at the desk
