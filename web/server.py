"""The local web server: receives a request, checks it, lets routes.py decide who answers, and sends the answer.

Every page is a normal link, so you can middle-click several manga into separate tabs: each tab is independent and
keeps its own place.
"""
import json
import mimetypes
import re
import threading
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import config
from web.download.download import Downloader
from web.library.thumbs import clean_cache
from web.routes import ACTIONS, PAGES, PICTURES, READS, SITE_PICTURES
from web.shared.jobs import Jobs
from web.shared.requests import ActionError, Request

MAX_REQUEST_BYTES = 1024 * 1024

# Each part of the web side has its own templates and static folder
PARTS = [Path(__file__).resolve().parent / name for name in ("shared", "library", "admin", "download")]
TEMPLATE_ROOTS = [part / "templates" for part in PARTS]
STATIC_ROOTS = [part / "static" for part in PARTS]

# Python asks Windows for the type of a file, and other programs can change that. With nosniff (see _send) a browser
# does not run a script that has a wrong type, so these two are fixed.
STATIC_TYPES = {".js": "text/javascript", ".css": "text/css"}

# {{> name}} in a template is replaced by templates/partials/name.html
INCLUDE = re.compile(r"\{\{>\s*([\w-]+)\s*\}\}")


def _find(roots, relative):
  """The first folder that has this file (and the path stays inside that folder)."""
  for root in roots:
    file = (root / relative).resolve()
    if root.resolve() in file.parents and file.is_file():
      return file
  raise LookupError


def make_handler(manga_root):
  class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
      pass  # keep the terminal clean

    # ----- requests -----

    def do_GET(self):
      if not self._allowed():
        return self._send(403, b"Forbidden", "text/plain")
      path, request = self._request()
      try:
        if path in PAGES:
          self._template(PAGES[path])
        elif path.startswith("/static/"):
          self._static(path[len("/static/"):])
        elif path in READS:
          read, waits = READS[path]
          self._json(self._look(read, request) if waits else read(request))
        elif path in PICTURES:
          body, kind = self._look(PICTURES[path], request)
          self._send(200, body, kind, "max-age=3600")
        elif path in SITE_PICTURES:
          if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
            return self._send(403, b"Forbidden", "text/plain")       # another website shows the address as a picture
          body, kind = SITE_PICTURES[path](request)
          self._send(200, body, kind, "no-store")                    # the browser does not save it on the disk
        else:
          self._not_found()
      except ConnectionError:
        pass  # the browser closed or reloaded the page mid-request: nothing to do
      except ActionError as exc:
        self._error(exc)
      except (LookupError, ValueError, OSError):
        try:
          self._not_found()
        except ConnectionError:
          pass

    def do_POST(self):
      if not self._allowed():
        return self._send(403, b"Forbidden", "text/plain")
      if not self.headers.get("Content-Type", "").startswith("application/json"):
        return self._send(415, b"Expected JSON", "text/plain")   # a plain form post from another site cannot send this
      path, request = self._request()
      if path not in ACTIONS:
        return self._not_found()
      try:
        request = request._replace(data=self._read_json())
        run, changes = ACTIONS[path]
        with self.server.jobs.change() if changes else nullcontext():
          result = run(request)
        self._json(result)
      except ConnectionError:
        pass  # the browser closed the page: the work itself is already finished
      except ActionError as exc:
        self._error(exc)
      except (LookupError, ValueError, TypeError):
        self._error(ActionError("Bad request."))
      except OSError as exc:
        self._error(ActionError(f"That did not work: {exc}", 500))

    def _request(self):
      """(the address without the ?..., the Request for the functions in routes.py)"""
      url = urlparse(self.path)
      query = {key: values[0] for key, values in parse_qs(url.query).items()}
      return url.path, Request(manga_root, query, {}, self.server.jobs, self.server.downloader)

    def _read_json(self):
      length = int(self.headers.get("Content-Length") or 0)
      if not 0 <= length <= MAX_REQUEST_BYTES:
        raise ActionError("The request is too big.")
      data = json.loads(self.rfile.read(length)) if length else {}
      if not isinstance(data, dict):
        raise ActionError("Expected a JSON object.")
      return data

    def _allowed(self):
      """Only this computer's own pages may talk to the server. Blocks other websites open in your browser
      (they could otherwise post to 127.0.0.1) and DNS-rebinding tricks."""
      port = self.server.server_address[1]
      if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
        return False
      origin = self.headers.get("Origin")
      return origin is None or origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def _look(self, function, request):
      """Files are only read inside the gate (see jobs.py). Sending comes after it, so a slow browser blocks nobody."""
      with self.server.jobs.gate.reading():
        return function(request)

    # ----- answers -----

    def _send(self, status, body, content_type, cache="no-cache"):
      self.send_response(status)
      self.send_header("Content-Type", content_type)
      self.send_header("Content-Length", str(len(body)))
      self.send_header("X-Content-Type-Options", "nosniff")      # the browser never guesses that a picture is a web page
      self.send_header("X-Frame-Options", "DENY")                # no other website can show our pages inside its own
      if cache:
        self.send_header("Cache-Control", cache)
      self.end_headers()
      self.wfile.write(body)

    def _json(self, payload):
      self._send(200, json.dumps(payload).encode(), "application/json")

    def _error(self, exc):
      self._send(exc.status, json.dumps({"error": str(exc)}).encode(), "application/json", cache=None)

    def _not_found(self):
      self._send(404, b"Not found", "text/plain")

    def _template(self, name):
      html = _find(TEMPLATE_ROOTS, name).read_text(encoding="utf-8")
      html = INCLUDE.sub(lambda m: _find(TEMPLATE_ROOTS, f"partials/{m.group(1)}.html").read_text(encoding="utf-8"), html)
      self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")

    def _static(self, relative):
      file = _find(STATIC_ROOTS, relative)
      kind = STATIC_TYPES.get(file.suffix) or mimetypes.guess_type(file.name)[0] or "application/octet-stream"
      if kind.startswith("text/"):
        kind += "; charset=utf-8"
      self._send(200, file.read_bytes(), kind)

  return Handler


class LibraryServer(ThreadingHTTPServer):
  daemon_threads = True

  def __init__(self, *args):
    self.jobs = Jobs()         # first: a failed start calls server_close too
    self.downloader = Downloader(config.NHENTAI_API_KEY)
    super().__init__(*args)

  def server_close(self):
    self.downloader.close()
    self.jobs.close()          # never leave a change running after the program is closed
    super().server_close()


def start_server(manga_root, port=0):
  """Start the library on a local port (0 = any free one). Returns (server, url)."""
  # 127.0.0.1 only: nothing outside this computer can reach it.
  server = LibraryServer(("127.0.0.1", port), make_handler(Path(manga_root)))
  threading.Thread(target=server.serve_forever, daemon=True).start()
  threading.Thread(target=clean_cache, daemon=True).start()       # beside it, so nobody waits for it
  return server, f"http://127.0.0.1:{server.server_address[1]}/"
