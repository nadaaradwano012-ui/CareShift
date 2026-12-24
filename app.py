"""CareShift-Lite - zero-dependency build of the CareShift web application.

Runs on the Python standard library alone: http.server for the web server,
sqlite3 for the database, plain Python strings for the HTML.

    python app.py
    open http://127.0.0.1:5000
"""

import os
import re
import sys
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import db
import handlers
import web
from views_common import error_page

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
PORT = int(os.environ.get("CARESHIFT_PORT", "5000"))

CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
    ".ico": "image/x-icon",
}

ROUTES = [
    ("GET", r"/", handlers.home),
    ("GET", r"/login", handlers.login_get),
    ("POST", r"/login", handlers.login_post),
    ("GET", r"/logout", handlers.logout),

    ("GET", r"/supervisor/dashboard", handlers.supervisor_dashboard),
    ("GET", r"/supervisor/staff", handlers.staff_list),
    ("GET", r"/supervisor/staff/new", handlers.staff_new_get),
    ("POST", r"/supervisor/staff/new", handlers.staff_new_post),
    ("GET", r"/supervisor/staff/(\d+)", handlers.staff_detail),
    ("GET", r"/supervisor/staff/(\d+)/edit", handlers.staff_edit_get),
    ("POST", r"/supervisor/staff/(\d+)/edit", handlers.staff_edit_post),
    ("POST", r"/supervisor/staff/(\d+)/toggle", handlers.staff_toggle),
    ("POST", r"/supervisor/staff/(\d+)/end-break", handlers.staff_end_break),

    ("GET", r"/supervisor/shifts", handlers.shifts_get),
    ("POST", r"/supervisor/shifts", handlers.shifts_post),
    ("POST", r"/supervisor/shifts/(\d+)/assign", handlers.shift_assign),
    ("POST", r"/supervisor/shifts/(\d+)/remove/(\d+)", handlers.shift_remove),

    ("GET", r"/supervisor/tasks", handlers.tasks_get),
    ("GET", r"/supervisor/tasks/new", handlers.task_new_get),
    ("POST", r"/supervisor/tasks/new", handlers.task_new_post),
    ("GET", r"/supervisor/tasks/(\d+)", handlers.task_detail),
    ("GET", r"/supervisor/tasks/(\d+)/recommend", handlers.task_recommend),
    ("POST", r"/supervisor/tasks/(\d+)/assign", handlers.task_assign),
    ("POST", r"/supervisor/tasks/(\d+)/reject", handlers.task_reject),
    ("POST", r"/supervisor/tasks/(\d+)/status", handlers.task_status),

    ("GET", r"/supervisor/requests", handlers.requests_page),
    ("POST", r"/supervisor/alerts/read-all", handlers.alerts_read_all),
    ("POST", r"/supervisor/alerts/(\d+)/read", handlers.alert_read),
    ("POST", r"/supervisor/requests/break/(\d+)/(approve|reject)", handlers.decide_break),
    ("POST", r"/supervisor/requests/assistance/(\d+)/(approve|reject)", handlers.decide_assistance),

    ("GET", r"/me/dashboard", handlers.staff_dashboard),
    ("GET", r"/me/tasks/(\d+)", handlers.staff_task_detail),
    ("POST", r"/me/tasks/(\d+)/status", handlers.staff_task_status),
    ("POST", r"/me/break-request", handlers.staff_break_request),
    ("POST", r"/me/assistance-request", handlers.staff_assistance_request),
    ("GET", r"/me/notifications", handlers.staff_notifications),
    ("POST", r"/me/notifications/(\d+)/read", handlers.staff_notification_read),

    ("GET", r"/admin/dashboard", handlers.admin_dashboard),
    ("POST", r"/admin/users/new", handlers.admin_user_new),
    ("POST", r"/admin/skills/new", handlers.admin_skill_new),
]

COMPILED = [(method, re.compile(pattern), view) for method, pattern, view in ROUTES]


class CareShiftHandler(BaseHTTPRequestHandler):
    server_version = "CareShiftLite/1.0"

    # -- helpers ---------------------------------------------------------
    def _cookies(self):
        raw = self.headers.get("Cookie")
        jar = {}
        if raw:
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
        request = web.Request(token, path, {k: v[0] for k, v in parse_qs(parsed.query).items()},
                              form, form_list)

        for route_method, pattern, view in COMPILED:
            if route_method != method:
                continue
            match = pattern.fullmatch(path)
            if not match:
                continue
            try:
                response = view(request, *match.groups())
            except Exception:  # keep the demo alive, show the trace in the console
                import traceback

                traceback.print_exc()
                response = web.Response(
                    error_page(request.user, 500, "Something went wrong on the server."),
                    status=500,
                )
            self._write(response)
            return

        self._write(
            web.Response(error_page(request.user, 404, "That page or record does not exist."),
                         status=404)
        )

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def log_message(self, fmt, *args):  # quieter console, still useful
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    db.init_db()
    if not db.is_seeded():
        db.seed_database()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), CareShiftHandler)
    print("CareShift-Lite running on http://127.0.0.1:{}  (Ctrl+C to stop)".format(PORT))
    print("Demo accounts: supervisor/super123, nurse1/nurse123, admin/admin123")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping.")
        server.shutdown()


if __name__ == "__main__":
    main()
