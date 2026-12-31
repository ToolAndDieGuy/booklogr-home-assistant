"""The two doors to BookLogr in Home Assistant.

PAGE_PORT is the page in the sidebar. Only Home Assistant's own proxy may use it, and it has already
checked who you are. API_PORT is for the integration, which has to show the token. Neither port is
opened to your network.
"""

from html import escape
import mimetypes
import os
from pathlib import Path
import re
import secrets
from wsgiref.util import FileWrapper

from api.app import app as booklogr

PAGE_PORT = 8099
API_PORT = 8100
# Always this address: https://developers.home-assistant.io/docs/apps/presentation#ingress
HOME_ASSISTANT = os.environ.get("INGRESS_FROM", "172.30.32.2")

WEB = Path("/web").resolve()
INDEX = (WEB / "index.html").read_text()
TOKEN = Path("/data/api_token").read_text().strip()
INGRESS_PATH = re.compile(r"(/[\w-]+)+")

mimetypes.add_type("text/javascript", ".js")


def _say(start_response, status, text):
    body = text.encode()
    start_response(status, [("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(body)))])
    return [body]


def _page(environ, start_response):
    """The app itself, told which address Home Assistant serves it under."""
    base = environ.get("HTTP_X_INGRESS_PATH", "").rstrip("/")
    if not INGRESS_PATH.fullmatch(base):
        base = ""
    head = f'<head><base href="{escape(base)}/"><script src="defaults.js"></script>'
    body = INDEX.replace("<head>", head, 1).encode()
    start_response("200 OK", [("Content-Type", "text/html; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store")])
    return [body]


def _file(path, environ, start_response):
    headers = [("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")]
    # Names under assets/ change with their contents.
    headers.append(("Cache-Control", "public, max-age=31536000, immutable" if path.parent.name == "assets" else "no-cache"))
    zipped = path.with_name(path.name + ".gz")
    if zipped.exists():
        headers.append(("Vary", "Accept-Encoding"))
        if "gzip" in environ.get("HTTP_ACCEPT_ENCODING", ""):
            path = zipped
            headers.append(("Content-Encoding", "gzip"))
    headers.append(("Content-Length", str(path.stat().st_size)))
    start_response("200 OK", headers)
    return environ.get("wsgi.file_wrapper", FileWrapper)(path.open("rb"))


def _sidebar(environ, start_response):
    if environ.get("REMOTE_ADDR") != HOME_ASSISTANT:
        return _say(start_response, "403 Forbidden", "Open this from Home Assistant.")
    path = environ.get("PATH_INFO", "/")
    if path.startswith("/api/"):
        environ["PATH_INFO"] = path[4:]
        return booklogr(environ, start_response)
    if environ["REQUEST_METHOD"] not in ("GET", "HEAD"):
        return _say(start_response, "405 Method Not Allowed", "Nothing to change here.")
    file = (WEB / path.lstrip("/")).resolve()
    if file.is_file() and file.is_relative_to(WEB) and file.name != "index.html":
        return _file(file, environ, start_response)
    return _page(environ, start_response)


def _integration(environ, start_response):
    given = environ.pop("HTTP_AUTHORIZATION", "").encode()
    if not secrets.compare_digest(given, f"Bearer {TOKEN}".encode()):
        return _say(start_response, "401 Unauthorized", "The token is wrong.")
    return booklogr(environ, start_response)


def app(environ, start_response):
    """Pick the door by the port that was really connected to, not by what the request says."""
    port = environ["gunicorn.socket"].getsockname()[1]
    return (_integration if port == API_PORT else _sidebar)(environ, start_response)
