"""Password hashing and timestamp helpers (standard library only)."""

import hashlib
import hmac
import os
from datetime import datetime

PBKDF2_ITERATIONS = 120_000
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def hash_password(password, salt=None, iterations=PBKDF2_ITERATIONS):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return "pbkdf2_sha256${}${}${}".format(iterations, salt, digest.hex())


def verify_password(password, stored):
    try:
        algorithm, iterations, salt, digest = stored.split("$")
    except (AttributeError, ValueError):
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    candidate = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations)
    ).hex()
    return hmac.compare_digest(candidate, digest)


def new_token():
    return os.urandom(24).hex()


def to_str(value):
    """datetime -> 'YYYY-MM-DD HH:MM:SS' (or None)."""
    if value is None:
        return None
    return value.strftime(TIME_FORMAT)


def parse_dt(value):
    """'YYYY-MM-DD HH:MM:SS' -> datetime (or None)."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.strptime(value, TIME_FORMAT)
    except ValueError:
        try:
            return datetime.strptime(value, "%Y-%m-%dT%H:%M")
        except ValueError:
            return None


def fmt(value, pattern="%H:%M"):
    parsed = parse_dt(value)
    return parsed.strftime(pattern) if parsed else "-"


def now():
    return datetime.now()
