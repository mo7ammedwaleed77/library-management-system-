"""Authentication, password hashing, user accounts and visitor sign up.   Owner: Person 2

Passwords are NEVER stored as plain text. We store  "salt:hash"  produced by PBKDF2.

Three kinds of accounts:
    admin, librarian -> staff (created by an administrator)
    member           -> a visitor of the library (created by sign up, linked to a row in `members`)
"""
import hashlib
import hmac
import os
import sqlite3
from datetime import date

import config
from database.db import get_connection
from services import validators

ITERATIONS = 100_000
ROLES = ("admin", "librarian")      # staff roles an administrator can create
MEMBER_ROLE = "member"              # visitors: only through sign up


def hash_password(password):
    """Turn a plain password into 'salt_hex:hash_hex'."""
    salt = os.urandom(16)                                  # random salt, different for every user
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return salt.hex() + ":" + key.hex()


def verify_password(password, stored):
    """Check a plain password against the stored 'salt:hash' string."""
    try:
        salt_hex, key_hex = stored.split(":")
        key = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), ITERATIONS)
    except ValueError:                                     # damaged hash in the database
        return False
    return hmac.compare_digest(key.hex(), key_hex)         # constant-time comparison


def login(username, password):
    """Return the user as a dict (id, username, full_name, role, member_id) or None if wrong credentials."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE username = ? COLLATE NOCASE",
                           ((username or "").strip(),)).fetchone()
    finally:
        conn.close()
    if row is None or not verify_password(password or "", row["password_hash"]):
        return None
    return {"id": row["id"], "username": row["username"], "full_name": row["full_name"],
            "role": row["role"], "member_id": row["member_id"]}


def _username_taken(conn, username):
    return conn.execute("SELECT 1 FROM users WHERE username = ? COLLATE NOCASE", (username,)).fetchone() is not None


# ---------------------------------------------------------------- visitor sign up
def register_member(full_name, phone, email, username, password, confirm_password):
    """A visitor creates his own account.

    Two rows are created together (one transaction): the library member and his login.
    Returns the new user id. Raises ValueError with a clear message when something is wrong.
    """
    if not config.ALLOW_SIGN_UP:
        raise ValueError("Sign up is turned off. Please ask the librarian to register you.")
    full_name = validators.require_text(full_name, "Full name", 100)
    phone = validators.validate_phone(phone)
    email = validators.validate_email(email)
    username = validators.validate_username(username)
    validators.validate_password(password)
    if password != confirm_password:
        raise ValueError("The two passwords are not the same.")

    conn = get_connection()
    try:
        with conn:
            if _username_taken(conn, username):
                raise ValueError("This username is already taken.")
            if email and conn.execute("SELECT 1 FROM members WHERE email = ?", (email,)).fetchone():
                raise ValueError("This email is already registered. Please ask the librarian for help.")
            member_id = conn.execute(
                "INSERT INTO members (name, phone, email, join_date) VALUES (?, ?, ?, ?)",
                (full_name, phone, email, date.today().isoformat())).lastrowid
            return conn.execute(
                "INSERT INTO users (username, password_hash, full_name, role, member_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (username, hash_password(password), full_name, MEMBER_ROLE, member_id)).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("The account could not be created. Try a different username or email.") from None
    finally:
        conn.close()


# ---------------------------------------------------------------- user management (admin)
def list_users():
    """All accounts (staff first, then visitors) with the number of loans each one issued."""
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT u.id, u.username, u.full_name, u.role,
                   (SELECT COUNT(*) FROM loans l WHERE l.issued_by = u.id) AS loans_issued
            FROM users u
            ORDER BY CASE u.role WHEN 'admin' THEN 0 WHEN 'librarian' THEN 1 ELSE 2 END, u.username
        """).fetchall()
    finally:
        conn.close()


def create_user(username, password, full_name, role):
    """Add a STAFF account (administrator or librarian). Visitors use register_member()."""
    username = validators.validate_username(username)
    password = validators.validate_password(password)
    full_name = validators.require_text(full_name, "Full name", 100)
    if role not in ROLES:
        raise ValueError("Please choose a role.")
    conn = get_connection()
    try:
        with conn:
            if _username_taken(conn, username):
                raise ValueError("This username is already taken.")
            return conn.execute(
                "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                (username, hash_password(password), full_name, role)).lastrowid
    finally:
        conn.close()


def change_password(user_id, new_password):
    """Set a new password without asking for the old one (the administrator's Reset password)."""
    new_password = validators.validate_password(new_password)
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                                  (hash_password(new_password), user_id))
            if cursor.rowcount == 0:
                raise ValueError("This user no longer exists.")
    finally:
        conn.close()


def change_own_password(user_id, current_password, new_password, confirm_password):
    """A logged-in user changes his own password (the current one must be correct)."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()
    if row is None or not verify_password(current_password or "", row["password_hash"]):
        raise ValueError("Your current password is not correct.")
    if new_password != confirm_password:
        raise ValueError("The two new passwords are not the same.")
    change_password(user_id, new_password)


def delete_user(user_id, acting_user_id):
    """Delete an account. Protected: yourself, the last admin, and staff who issued loans."""
    if user_id == acting_user_id:
        raise ValueError("You cannot delete your own account.")
    conn = get_connection()
    try:
        with conn:
            user = conn.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
            if user is None:
                raise ValueError("This user no longer exists.")
            if user["role"] == "admin":
                admins = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0]
                if admins <= 1:
                    raise ValueError("The last administrator cannot be deleted.")
            issued = conn.execute("SELECT COUNT(*) FROM loans WHERE issued_by = ?", (user_id,)).fetchone()[0]
            if issued:
                raise ValueError(f"This user issued {issued} loan(s), so the account is kept for the history.")
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    finally:
        conn.close()
