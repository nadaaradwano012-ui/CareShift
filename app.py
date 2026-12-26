"""CareShift - zero-dependency build of the CareShift web application.

Runs on the Python standard library alone: http.server for the web server,
sqlite3 for the database, plain Python strings for the HTML.

    python app.py
    open http://127.0.0.1:5000
"""

import os
import re
import sqlite3
import sys
import traceback
import uuid
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import db
import handlers
import ui
import web

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

# Hosting platforms (Render, Railway, Fly, ...) inject PORT and expect the app
# to listen on every interface. Locally nothing is set, so it stays on
# http://127.0.0.1:5000 exactly as before.
_ENV_PORT = os.environ.get("CARESHIFT_PORT") or os.environ.get("PORT") or ""
try:
    PORT = int(_ENV_PORT or "5000")
except ValueError:
    PORT = 5000
HOST = "0.0.0.0" if _ENV_PORT else "127.0.0.1"
HOSTED = bool(_ENV_PORT) or os.environ.get("RENDER") == "true"

CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".ico": "image/x-icon",
}

ROUTES = [
    ("GET", r"/healthz", handlers.health),
    ("GET", r"/", handlers.home),
    ("GET", r"/login", handlers.login_get),
    ("POST", r"/login", handlers.login_post),
    ("GET", r"/logout", handlers.logout),
    ("POST", r"/profile/password", handlers.profile_password),

    ("GET", r"/supervisor/dashboard", handlers.supervisor_dashboard),
    ("GET", r"/supervisor/staff", handlers.staff_list),
    ("GET", r"/supervisor/staff/new", handlers.staff_new_get),
    ("POST", r"/supervisor/staff/new", handlers.staff_new_post),
    ("GET", r"/supervisor/staff/(\d+)", handlers.staff_detail),
    ("GET", r"/supervisor/staff/(\d+)/edit", handlers.staff_edit_get),
    ("POST", r"/supervisor/staff/(\d+)/edit", handlers.staff_edit_post),
    ("POST", r"/supervisor/staff/(\d+)/toggle", handlers.staff_toggle),

    ("GET", r"/supervisor/shifts", handlers.shifts_get),
    ("POST", r"/supervisor/shifts", handlers.shifts_post),
    ("POST", r"/supervisor/shifts/(\d+)/assign", handlers.shift_assign),
    ("POST", r"/supervisor/shifts/(\d+)/remove/(\d+)", handlers.shift_remove),

    ("GET", r"/supervisor/tasks", handlers.tasks_get),
    ("GET", r"/supervisor/tasks/new", handlers.task_new_get),
    ("POST", r"/supervisor/tasks/new", handlers.task_new_post),
    ("GET", r"/supervisor/tasks/(\d+)", handlers.task_detail),
    ("POST", r"/supervisor/tasks/(\d+)/status", handlers.task_status),
    ("GET", r"/supervisor/tasks/(\d+)/assign", handlers.task_assign_page),
    ("POST", r"/supervisor/tasks/(\d+)/assign", handlers.task_assign),
    ("POST", r"/supervisor/tasks/(\d+)/reject", handlers.task_reject),
    ("GET", r"/supervisor/assignments", handlers.assignments_page),

    ("GET", r"/supervisor/breaks", handlers.breaks_page),
    ("POST", r"/supervisor/breaks/(\d+)/(approve|reject|start|end)", handlers.break_action),
    ("GET", r"/supervisor/assistance", handlers.assistance_page),
    ("POST", r"/supervisor/assistance/(\d+)/(review|resolve|reject)", handlers.assistance_action),

    ("GET", r"/supervisor/alerts", handlers.alerts_page),
    ("POST", r"/supervisor/alerts/read-all", handlers.alerts_read_all),
    ("POST", r"/supervisor/alerts/(\d+)/read", handlers.alert_read),
    ("GET", r"/supervisor/audit", handlers.audit_page),
    ("GET", r"/supervisor/profile", handlers.supervisor_profile),

    ("GET", r"/me/dashboard", handlers.staff_dashboard),
    ("GET", r"/me/tasks", handlers.staff_tasks_page),
    ("GET", r"/me/tasks/(\d+)", handlers.staff_task_detail),
    ("POST", r"/me/tasks/(\d+)/status", handlers.staff_task_status),
    ("GET", r"/me/breaks", handlers.staff_breaks_page),
    ("POST", r"/me/breaks/request", handlers.staff_break_request),
    ("POST", r"/me/breaks/(\d+)/start", handlers.staff_break_start),
    ("POST", r"/me/breaks/(\d+)/end", handlers.staff_break_end),
    ("GET", r"/me/assistance", handlers.staff_assistance_page),
    ("POST", r"/me/assistance", handlers.staff_assistance_request),
    ("GET", r"/me/notifications", handlers.staff_notifications),
    ("POST", r"/me/notifications/(\d+)/read", handlers.staff_notification_read),
    ("GET", r"/me/profile", handlers.staff_profile),

    ("GET", r"/admin/dashboard", handlers.admin_dashboard),
    ("GET", r"/admin/users", handlers.admin_users),
    ("POST", r"/admin/users/new", handlers.admin_user_new),
    ("POST", r"/admin/users/(\d+)/toggle", handlers.admin_user_toggle),
    ("GET", r"/admin/staff", handlers.admin_staff),
    ("GET", r"/admin/roles", handlers.admin_roles),
    ("GET", r"/admin/skills", handlers.admin_skills),
    ("POST", r"/admin/skills/new", handlers.admin_skill_new),
    ("GET", r"/admin/audit", handlers.admin_audit),
    ("GET", r"/admin/profile", handlers.admin_profile),
]

COMPILED = [(method, re.compile(pattern), view) for method, pattern, view in ROUTES]


class CareShiftHandler(BaseHTTPRequestHandler):
    server_version = "CareShift/2.0"

    def _cookies(self):
        raw = self.headers.get("Cookie")
        jar = {}
        if not raw:
            return jar
        parsed = SimpleCookie()
        try:
            parsed.load(raw)
        except Exception:
            return jar
        for key, morsel in parsed.items():
            jar[key] = morsel.value
        return jar

    def _read_form(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}, {}
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        parsed = parse_qs(raw, keep_blank_values=True)
        return {key: values[0] for key, values in parsed.items()}, parsed

    def _write(self, response):
        self.send_response(response.status)
        self.send_header("Content-Type", response.content_type)
        self.send_header("Content-Length", str(len(response.body)))
        for key, value in response.headers.items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(response.body)

    def _serve_static(self, path):
        relative = path[len("/static/"):]
        safe_path = os.path.normpath(os.path.join(STATIC_DIR, relative))
        if not safe_path.startswith(STATIC_DIR) or not os.path.isfile(safe_path):
            self._write(web.Response("Not found", status=404, content_type="text/plain"))
            return
        extension = os.path.splitext(safe_path)[1].lower()
        with open(safe_path, "rb") as handle:
            payload = handle.read()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPES.get(extension, "application/octet-stream"))
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        self.wfile.write(payload)

    def _dispatch(self, method):
        parsed = urlsplit(self.path)
        path = parsed.path

        if path.startswith("/static/"):
            self._serve_static(path)
            return

        cookies = self._cookies()
        token = cookies.get(web.COOKIE_NAME, "")
        form, form_list = ({}, {}) if method == "GET" else self._read_form()
        secure = (self.headers.get("X-Forwarded-Proto", "").lower() == "https"
                  or self.headers.get("X-Forwarded-Ssl", "") == "on")
        request = web.Request(token, path, {k: v[0] for k, v in parse_qs(parsed.query).items()},
                              form, form_list, secure=secure)

        for route_method, pattern, view in COMPILED:
            if route_method != method:
                continue
            match = pattern.fullmatch(path)
            if not match:
                continue
            try:
                response = view(request, *match.groups())
            except Exception as error:
                response = self._server_error(path, error)
            self._write(response)
            return

        self._write(web.Response(
            ui.standalone("Not found",
                          '<div style="padding:48px;text-align:center"><h1>404</h1>'
                          "<p>That page does not exist.</p>"
                          "<p><a href='/'>Back to my dashboard</a></p></div>"),
            status=404))

    def _server_error(self, path, error):
        """Render a friendly 500 page and print the full traceback to the terminal."""
        reference = uuid.uuid4().hex[:8]
        detail = traceback.format_exc()
        banner = "=== CareShift error {} on {} ===".format(reference, path)
        sys.stderr.write("\n{}\n{}\n".format(banner, detail))
        sys.stderr.flush()
        try:
            with open(os.path.join(BASE_DIR, "careshift-errors.log"), "a",
                      encoding="utf-8") as log:
                log.write("{}\n{}\n\n".format(banner, detail))
        except OSError:
            pass
        hint = ""
        if isinstance(error, sqlite3.DatabaseError):
            hint = ("This is a database problem. Close the app, delete careshift.db next to "
                    "app.py, and start it again: a fresh demo database is created on startup.")
        return web.Response(
            ui.error_page(500, "Something went wrong on the server",
                          "Technical detail: {}: {}".format(type(error).__name__, error),
                          reference, hint),
            status=500)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    print("CareShift - Python {} on {}".format(sys.version.split()[0], sys.platform), flush=True)
    print("Database: {}".format(db.DB_PATH), flush=True)
    try:
        state = db.ensure_schema()
    except Exception:
        print("\nThe database could not be prepared. Full detail below:\n", flush=True)
        traceback.print_exc()
        print("\nDelete careshift.db next to app.py and start again.", flush=True)
        return

    if state == "rebuilt":
        print("The existing careshift.db was from an older version of CareShift. It has been "
              "renamed (careshift.db.old-...) and a fresh demo database was created.", flush=True)
    elif state == "created":
        print("Created a new database.", flush=True)

    try:
        if not db.is_seeded():
            db.seed_database()
    except Exception:
        print("\nSeeding failed. Full detail below:\n", flush=True)
        traceback.print_exc()
        return

    try:
        server = ThreadingHTTPServer((HOST, PORT), CareShiftHandler)
    except OSError as error:
        print("Could not listen on {}:{}: {}".format(HOST, PORT, error), flush=True)
        print("Another copy may already be running. Close it, or start with "
              "CARESHIFT_PORT=5055 python app.py", flush=True)
        return

    print("Sessions signed with: {}".format(web.secret_source()), flush=True)
    if HOSTED:
        print("Hosted mode: listening on {}:{}. The database is a local file, so demo data "
              "resets whenever the instance restarts or sleeps.".format(HOST, PORT), flush=True)
    else:
        print("CareShift running on http://127.0.0.1:{}  (Ctrl+C to stop)".format(PORT),
              flush=True)
    print("Demo accounts: supervisor/super123, nurse1/nurse123, admin/admin123", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.", flush=True)
        server.shutdown()


if __name__ == "__main__":
    main()
