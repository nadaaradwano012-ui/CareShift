"""Tiny request/response and session layer on top of http.server (stdlib only).

Sessions are stored in the cookie itself, signed with HMAC-SHA256, so a restart
of the process (or a second worker) does not sign anybody out. The signing key
comes from the CARESHIFT_SECRET environment variable when it is set; otherwise a
key is generated once and kept in `.careshift-secret` next to app.py.
"""

import base64
import binascii
import hashlib
import hmac
import json
import os
import threading
import time

COOKIE_NAME = "careshift_session"
SESSION_TTL_SECONDS = 7 * 24 * 60 * 60      # a week; plenty for a demo
TOKEN_VERSION = "v1"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SECRET_FILE = os.path.join(BASE_DIR, ".careshift-secret")

# Flash messages are one-shot and short lived, so they stay in memory, keyed by
# the session id that travels inside the signed cookie.
FLASH = {}
FLASH_LOCK = threading.Lock()


class Response:
    def __init__(self, body="", status=200, headers=None,
                 content_type="text/html; charset=utf-8"):
        self.body = body.encode("utf-8")
        self.status = status
        self.headers = dict(headers or {})
        self.content_type = content_type


def redirect(location, status=303):
    return Response("", status=status, headers={"Location": location})


# ---------------------------------------------------------------------------
# signing key
# ---------------------------------------------------------------------------
def _load_secret():
    for name in ("CARESHIFT_SECRET", "SECRET_KEY"):
        value = os.environ.get(name)
        if value:
            return value.encode("utf-8")
    try:
        with open(SECRET_FILE, "r", encoding="utf-8") as handle:
            stored = handle.read().strip()
        if stored:
            return stored.encode("utf-8")
    except OSError:
        pass
    generated = os.urandom(32).hex()
    try:
        with open(SECRET_FILE, "w", encoding="utf-8") as handle:
            handle.write(generated)
        try:
            os.chmod(SECRET_FILE, 0o600)
        except OSError:
            pass
    except OSError:
        pass
    return generated.encode("utf-8")


SECRET = _load_secret()


def secret_source():
    """Where the signing key came from, for the startup message."""
    if os.environ.get("CARESHIFT_SECRET") or os.environ.get("SECRET_KEY"):
        return "environment variable"
    if os.path.exists(SECRET_FILE):
        return "file .careshift-secret"
    return "memory only (restarts will sign everybody out)"


# ---------------------------------------------------------------------------
# token signing
# ---------------------------------------------------------------------------
def _b64encode(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(text):
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _sign(payload):
    return hmac.new(SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()


def new_session(user_id):
    """Return a signed token for this user. No server-side state is kept."""
    from security import new_token

    payload = json.dumps({"u": int(user_id), "s": new_token()[:16],
                          "e": int(time.time()) + SESSION_TTL_SECONDS},
                         separators=(",", ":"))
    encoded = _b64encode(payload.encode("utf-8"))
    return "{}.{}.{}".format(TOKEN_VERSION, encoded, _sign(encoded))


def read_session(token):
    """Return {'user_id': int, 'sid': str} for a valid token, else None."""
    if not token:
        return None
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != TOKEN_VERSION:
        return None
    _, encoded, signature = parts
    if not hmac.compare_digest(signature, _sign(encoded)):
        return None
    try:
        data = json.loads(_b64decode(encoded).decode("utf-8"))
        user_id = int(data["u"])
        expires = int(data.get("e") or 0)
        sid = str(data.get("s") or "")
    except (ValueError, KeyError, TypeError, binascii.Error, UnicodeDecodeError):
        return None
    if expires and expires < int(time.time()):
        return None
    return {"user_id": user_id, "sid": sid}


def drop_session(token):
    session = read_session(token)
    if session:
        with FLASH_LOCK:
            FLASH.pop(session["sid"], None)


def session_cookie(token, secure=False):
    cookie = "{}={}; Path=/; HttpOnly; SameSite=Lax; Max-Age={}".format(
        COOKIE_NAME, token, SESSION_TTL_SECONDS)
    if secure:
        cookie += "; Secure"
    return cookie


def clear_cookie(secure=False):
    cookie = "{}={}; Path=/; Max-Age=0; HttpOnly; SameSite=Lax".format(COOKIE_NAME, "")
    if secure:
        cookie += "; Secure"
    return cookie


class Request:
    def __init__(self, token, path, query, form, form_list, secure=False):
        self.token = token
        self.path = path
        self.query = query          # dict of str -> str
        self.form = form            # dict of str -> str (first value)
        self.form_list = form_list  # dict of str -> list of str
        self.secure = secure        # request arrived over HTTPS
        self.user = None

    def session(self):
        return read_session(self.token)

    def flash(self, category, message):
        session = self.session()
        if not session:
            return
        with FLASH_LOCK:
            if len(FLASH) > 1000:       # keep the dict from growing without bound
                FLASH.clear()
            messages = FLASH.setdefault(session["sid"], [])
            messages.append((category, message))
            del messages[:-6]

    def take_flash(self):
        session = self.session()
        if not session:
            return []
        with FLASH_LOCK:
            return FLASH.pop(session["sid"], [])

    def query_value(self, name, default=""):
        return self.query.get(name, default)
