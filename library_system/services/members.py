"""Member operations: list, search, add, edit, delete.   Owner: Person 4"""
import sqlite3
from datetime import date

from database.db import get_connection
from services import validators

_SELECT = """
    SELECT m.id, m.name, m.phone, m.email, m.join_date,
           (SELECT COUNT(*) FROM loans l
             WHERE l.member_id = m.id AND l.return_date IS NULL) AS active_loans
    FROM members m
"""


def _like(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_members(keyword=""):
    """Search by name, phone or email."""
    keyword = (keyword or "").strip()
    sql, params = _SELECT, []
    if keyword:
        sql += (" WHERE m.name LIKE ? ESCAPE '\\' OR m.phone LIKE ? ESCAPE '\\' "
                "OR m.email LIKE ? ESCAPE '\\'")
        params = [_like(keyword)] * 3
    sql += " ORDER BY m.name"
    conn = get_connection()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def get_all_members():
    return search_members()


def get_member(member_id):
    conn = get_connection()
    try:
        return conn.execute(_SELECT + " WHERE m.id = ?", (member_id,)).fetchone()
    finally:
        conn.close()


def add_member(name, phone, email):
    """Validate, then INSERT. Returns the new member id."""
    name = validators.require_text(name, "Name", 100)
    phone = validators.validate_phone(phone)
    email = validators.validate_email(email)      # empty email is stored as NULL (UNIQUE-safe)
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "INSERT INTO members (name, phone, email, join_date) VALUES (?, ?, ?, ?)",
                (name, phone, email, date.today().isoformat()))
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Another member already uses this email.") from None
    finally:
        conn.close()


def update_member(member_id, name, phone, email):
    name = validators.require_text(name, "Name", 100)
    phone = validators.validate_phone(phone)
    email = validators.validate_email(email)
    conn = get_connection()
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE members SET name = ?, phone = ?, email = ? WHERE id = ?",
                (name, phone, email, member_id))
            if cursor.rowcount == 0:
                raise ValueError("This member no longer exists.")
    except sqlite3.IntegrityError:
        raise ValueError("Another member already uses this email.") from None
    finally:
        conn.close()


def delete_member(member_id):
    """Delete a member. Members with loan records are protected (the history must stay)."""
    conn = get_connection()
    try:
        with conn:
            loans = conn.execute("SELECT COUNT(*) FROM loans WHERE member_id = ?", (member_id,)).fetchone()[0]
            if loans:
                raise ValueError(f"This member has {loans} loan record(s) and cannot be deleted.")
            conn.execute("DELETE FROM members WHERE id = ?", (member_id,))
    finally:
        conn.close()
