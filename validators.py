"""Reusable input checks.

Every function returns the cleaned value, or raises ValueError with a message that is
safe to show to the user. The services call these BEFORE touching the database,
so bad input never reaches it.
"""
import re

import config

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9][0-9 \-]{6,18}$")          # 7 to 20 characters
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


def require_text(value, field_name, max_length=100):
    """A required text field: must not be empty or too long."""
    text = (value or "").strip()
    if not text:
        raise ValueError(f"{field_name} is required.")
    if len(text) > max_length:
        raise ValueError(f"{field_name} must be at most {max_length} characters.")
    return text


def parse_int(value, field_name, minimum=None, maximum=None, required=True):
    """Turn user text into a whole number inside an allowed range."""
    text = "" if value is None else str(value).strip()
    if text == "":
        if required:
            raise ValueError(f"{field_name} is required.")
        return None
    try:
        number = int(text)
    except ValueError:
        raise ValueError(f"{field_name} must be a whole number.") from None
    if minimum is not None and number < minimum:
        raise ValueError(f"{field_name} must be at least {minimum}.")
    if maximum is not None and number > maximum:
        raise ValueError(f"{field_name} must be at most {maximum}.")
    return number


def validate_email(value):
    """Optional field. Returns a lower-case email, or None when left empty."""
    text = (value or "").strip().lower()
    if not text:
        return None
    if not EMAIL_PATTERN.match(text):
        raise ValueError("Email is not valid (example: name@example.com).")
    return text


def validate_phone(value):
    """Optional field. Returns the phone number, or None when left empty."""
    text = (value or "").strip()
    if not text:
        return None
    if not PHONE_PATTERN.match(text):
        raise ValueError("Phone must contain 7 to 20 digits (spaces, - and a leading + are allowed).")
    return text


def validate_username(value):
    text = (value or "").strip()
    if not USERNAME_PATTERN.match(text):
        raise ValueError("Username must be 3 to 30 characters: letters, digits, dot, dash or underscore.")
    return text


def validate_password(password):
    if password is None or len(password) < config.MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {config.MIN_PASSWORD_LENGTH} characters.")
    return password
