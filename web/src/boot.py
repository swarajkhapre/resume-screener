"""Runs the unchanged FastAPI app inside a browser. Only what a browser lacks is swapped out: threads, sockets and PDFium."""

import hashlib
import json
import os
import sys
import types
from pathlib import Path

os.environ.update(DATA_DIR="/data", ALLOW_SIGNUP="false", RATE_LIMITS="false", WEB_DIR="/none")
sys.path.insert(0, "/srv")

import anyio.to_thread  # noqa: E402
from pyodide.ffi import to_js  # noqa: E402


async def _here(func, *args, **_):
    """There are no threads, so blocking calls run in place."""
    return func(*args)


anyio.to_thread.run_sync = _here
sys.modules["pypdfium2"] = types.ModuleType("pypdfium2")  # its text arrives from the page instead

from app import parse  # noqa: E402
from app.main import create_app  # noqa: E402

_texts: dict[str, dict] = {}  # by the hash of the PDF they came from


def remember(data, found):
    """The page has read a PDF with its own PDFium; keep the text for when the app asks."""
    _texts[hashlib.sha256(data.to_bytes()).hexdigest()] = json.loads(found)


def _pdf(data: bytes) -> str:
    found = _texts.get(hashlib.sha256(data).hexdigest(), {"error": "damaged"})
    if found.get("error") == "password":
        raise parse.Unreadable("The PDF is password protected.")
    if "error" in found:
        raise parse.Unreadable("The PDF is damaged and can't be opened.")
    return found["text"]


parse._pdf = _pdf
app = create_app()
await app.router.lifespan_context(app).__aenter__()  # noqa: F704, PLE1142
_cookie = Path("/data/cookie")


async def handle(method, url, content_type, body):
    """One request through the app, as a server would pass it."""
    data = body.to_bytes()
    path, _, query = url.partition("?")
    headers = [(b"host", b"local"), (b"content-length", str(len(data)).encode())]
    if content_type:
        headers.append((b"content-type", content_type.encode()))
    if _cookie.exists():
        headers.append((b"cookie", _cookie.read_bytes()))
    scope = {
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http", "path": path,
        "raw_path": path.encode(), "query_string": query.encode(), "root_path": "", "headers": headers, "client": ("local", 0), "server": ("local", 80),
    }  # fmt: skip
    status, sent, out, asked = 500, [], [], False

    async def receive():
        nonlocal asked
        if asked:
            return {"type": "http.disconnect"}
        asked = True
        return {"type": "http.request", "body": data, "more_body": False}

    async def send(message):
        nonlocal status, sent
        if message["type"] == "http.response.start":
            status, sent = message["status"], message["headers"]
        else:
            out.append(message.get("body", b""))

    try:
        await app(scope, receive, send)
    except Exception:
        if not out:  # the app has already answered with its own error page otherwise
            raise
    kept = []
    for name, value in sent:
        if name == b"set-cookie":
            pair = value.split(b";")[0]
            if pair.endswith((b"=", b'=""')):
                _cookie.unlink(missing_ok=True)
            else:
                _cookie.write_bytes(pair)
        else:
            kept.append((name.decode(), value.decode()))
    return to_js([status, json.dumps(kept), b"".join(out)])


to_js([handle, remember])
