"""Authentication, password hashing and user accounts.   Owner: Person 2

Passwords are NEVER stored as plain text. We store  "salt:hash"  produced by PBKDF2.
"""
import hashlib
import hmac
import os
import sqlite3

from database.db import get_connection
from services import validators

ITERATIONS = 100_000
ROLES = ("admin", "librarian")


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
    """Return the user as a dict (id, username, full_name, role) or None if wrong credentials."""
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM users WHERE username = ?", ((username or "").strip(),)).fetchone()
    finally:
        conn.close()
    if row is None or not verify_password(password or "", row["password_hash"]):
        return None
    return {"id": row["id"], "username": row["username"],
            "full_name": row["full_name"], "role": row["role"]}


# ---------------------------------------------------------------- user management (admin)
def list_users():
    """All users with the number of loans each one issued."""
    conn = get_connection()
    try:
        return conn.execute("""
            SELECT u.id, u.username, u.full_name, u.role,
                   (SELECT COUNT(*) FROM loans l WHERE l.issued_by = u.id) AS loans_issued
            FROM users u
            ORDER BY u.role, u.username
        """).fetchall()
    finally:
        conn.close()


def create_user(username, password, full_name, role):
    """Add a user. Raises ValueError with a clear message when something is wrong."""
    username = validators.validate_username(username)
    password = validators.validate_password(password)
    full_name = validators.require_text(full_name, "Full name", 100)
    if role not in ROLES:
        raise ValueError("Please choose a role.")
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
                (username, hash_password(password), full_name, role))
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("This username is already taken.") from None
    finally:
        conn.close()


def change_password(user_id, new_password):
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


def delete_user(user_id, acting_user_id):
    """Delete a user. Protected: yourself, the last admin, and users who issued loans."""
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
