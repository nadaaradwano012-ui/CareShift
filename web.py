"""Tiny request/response and session layer on top of http.server (stdlib only)."""

import threading

COOKIE_NAME = "careshift_session"

# In-memory sessions: token -> {"user_id": int, "flash": [(category, message)]}
SESSIONS = {}
SESSION_LOCK = threading.Lock()


class Response:
    def __init__(self, body="", status=200, headers=None,
                 content_type="text/html; charset=utf-8"):
        self.body = body.encode("utf-8")
        self.status = status
        self.headers = dict(headers or {})
        self.content_type = content_type


def redirect(location, status=303):
    return Response("", status=status, headers={"Location": location})


def new_session(user_id):
    from security import new_token

    token = new_token()
    with SESSION_LOCK:
        SESSIONS[token] = {"user_id": user_id, "flash": []}
    return token


def drop_session(token):
    with SESSION_LOCK:
        SESSIONS.pop(token, None)


class Request:
    def __init__(self, token, path, query, form, form_list):
        self.token = token
        self.path = path
        self.query = query          # dict of str -> str
        self.form = form            # dict of str -> str (first value)
        self.form_list = form_list  # dict of str -> list of str
        self.user = None

    def session(self):
        with SESSION_LOCK:
            return SESSIONS.get(self.token)

    def flash(self, category, message):
        with SESSION_LOCK:
            session = SESSIONS.get(self.token)
            if session is not None:
                session["flash"].append((category, message))

    def take_flash(self):
        with SESSION_LOCK:
            session = SESSIONS.get(self.token)
            if session is None:
                return []
            messages = session["flash"]
            session["flash"] = []
            return messages

    def query_value(self, name, default=""):
        return self.query.get(name, default)
