"""Local web library + reader.

Every page is a normal link, so you can middle-click several manga into separate
tabs: each tab is independent and keeps its own place.
"""
import json
import mimetypes
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from terminal.shared.utils import list_images, list_subfolders
from web.reader import chapters as chapter_edit
from web.library.library import (
    author_thumb_source, find_author, find_manga, manga_thumb_source, scan_pages, version_of,
)
from web.library import meta as gallery_meta
from web.library.thumbs import make_thumb
from terminal.author_menu.shared import merge_service
from send2trash import send2trash

_merge_lock = threading.Lock()

WEB_FOLDER = Path(__file__).resolve().parent
DOMAINS = ("shared", "library", "reader")
TEMPLATE_ROOTS = [WEB_FOLDER / d / "templates" for d in DOMAINS]
STATIC_ROOTS = [WEB_FOLDER / d / "static" for d in DOMAINS]


def _find(roots, relative):
  """First domain folder that has this file (and the path stays inside that folder)."""
  for root in roots:
    file = (root / relative).resolve()
    if root.resolve() in file.parents and file.is_file():
      return file
  raise LookupError

# {{> name}} in a template is replaced by templates/partials/name.html
INCLUDE = re.compile(r"\{\{>\s*([\w-]+)\s*\}\}")

# URL path -> template file
PAGES = {
    "/": "library.html",
    "/author": "library.html",
    "/manga": "manga.html",
    "/read": "reader.html",
}


def make_handler(manga_root):
  class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
      pass  # keep the terminal clean

    # ----- responses -----

    def _send(self, status, body, content_type, cache="no-cache"):
      self.send_response(status)
      self.send_header("Content-Type", content_type)
      self.send_header("Content-Length", str(len(body)))
      if cache:
        self.send_header("Cache-Control", cache)
      self.end_headers()
      self.wfile.write(body)

    def _json(self, payload):
      self._send(200, json.dumps(payload).encode(), "application/json")

    def _not_found(self):
      self._send(404, b"Not found", "text/plain")

    def _allowed(self):
      """Only this computer's own pages may talk to the server. Blocks other websites open in your browser
      (they could otherwise post to 127.0.0.1) and DNS-rebinding tricks."""
      port = self.server.server_address[1]
      if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
        return False
      origin = self.headers.get("Origin")
      return origin is None or origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def _template(self, name):
      html = _find(TEMPLATE_ROOTS, name).read_text(encoding="utf-8")
      html = INCLUDE.sub(
          lambda m: _find(TEMPLATE_ROOTS, f"partials/{m.group(1)}.html").read_text(encoding="utf-8"),
          html,
      )
      self._send(200, html.encode("utf-8"), "text/html; charset=utf-8")

    def _static(self, relative):
      file = _find(STATIC_ROOTS, relative)
      kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
      if kind.startswith("text/") or kind == "application/javascript":
        kind += "; charset=utf-8"
      self._send(200, file.read_bytes(), kind)

    # ----- routing -----

    def do_GET(self):
      if not self._allowed():
        return self._send(403, b"Forbidden", "text/plain")
      url = urlparse(self.path)
      query = {k: v[0] for k, v in parse_qs(url.query).items()}
      author, manga = query.get("a"), query.get("m")
      try:
        if url.path in PAGES:
          self._template(PAGES[url.path])
        elif url.path.startswith("/static/"):
          self._static(url.path[len("/static/"):])
        elif url.path == "/api/library":
          self._json(self._library())
        elif url.path == "/api/author":
          self._json(self._author(author))
        elif url.path == "/api/manga":
          self._json(self._manga(author, manga))
        elif url.path == "/thumb":
          self._thumb(author, manga)
        elif url.path == "/pthumb":
          self._page_thumb(author, manga, query.get("i", ""))
        elif url.path == "/img":
          self._image(author, manga, query.get("i", ""))
        else:
          self._not_found()
      except ConnectionError:
        pass  # the browser closed or reloaded the page mid-request: nothing to do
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
      url = urlparse(self.path)
      query = {k: v[0] for k, v in parse_qs(url.query).items()}
      if url.path not in ("/api/chapter/plan", "/api/chapter/mark", "/api/merge/plan", "/api/merge/run",
                      "/api/manga/delete"):
        return self._not_found()
      try:
        if url.path in ("/api/merge/plan", "/api/merge/run"):
          length = int(self.headers.get("Content-Length", 0))
          if length <= 0 or length > 256 * 1024:
            return self._send(400, b"Invalid request size", "text/plain")
          data = json.loads(self.rfile.read(length))
          if not isinstance(data, dict):
            return self._send(400, b"Expected a JSON object", "text/plain")
          author_folder = find_author(manga_root, query.get("a") or "")
          if author_folder is None:
            return self._send(404, b"Author not found", "text/plain")
          if url.path == "/api/merge/plan":
            try:
              return self._json(merge_service.preview(author_folder, data.get("names")))
            except merge_service.MergeError as exc:
              return self._send(400, json.dumps({"error": str(exc)}).encode(), "application/json", cache=None)
          if not _merge_lock.acquire(blocking=False):
            return self._send(409, json.dumps({"error": "Another merge is already running."}).encode(), "application/json", cache=None)
          try:
            try:
              result = merge_service.execute(author_folder, data.get("names"))
            except merge_service.MergeError as exc:
              return self._send(400, json.dumps({"error": str(exc)}).encode(), "application/json", cache=None)
            return self._json(result)
          finally:
            _merge_lock.release()
        folder = self._require_manga(query.get("a"), query.get("m"))
        if url.path == "/api/manga/delete":
          # to the recycle bin (never erased)
          try:
            send2trash(str(folder))
          except Exception as exc:
            return self._send(500, json.dumps({"error": f"Could not move it to the recycle bin: {exc}"}).encode(),
                              "application/json", cache=None)
          return self._json({"deleted": folder.name})
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length))
        # "plan" only says what would change (for the confirmation popup); "mark" does it
        try:
          plan = chapter_edit.plan_new_chapter(folder, int(data["index"]))
          if url.path == "/api/chapter/mark":
            chapter_edit.apply(plan)
        except chapter_edit.MarkError as exc:
          return self._send(409, json.dumps({"error": str(exc)}).encode(), "application/json", cache=None)
        self._json({"lines": plan.lines, "inside": plan.inside is not None})
      except LookupError:
        self._not_found()
      except (ValueError, KeyError, TypeError):
        self._send(400, b"Bad request", "text/plain")

    # ----- data -----

    def _require_manga(self, author, manga):
      folder = find_manga(manga_root, author, manga)
      if folder is None:
        raise LookupError
      return folder

    def _library(self):
      authors = []
      for folder in sorted(list_subfolders(manga_root), key=lambda f: f.name.casefold()):
        authors.append({
            "name": folder.name,
            "count": len(list_subfolders(folder)),
            "thumb": author_thumb_source(folder) is not None,
        })
      return authors

    def _author(self, author):
      folder = find_author(manga_root, author or "")
      if folder is None:
        raise LookupError
      manga = []
      for item in list_subfolders(folder):
        images = list_images(item)
        if not images:
          continue
        manga.append({
            "name": item.name,
            "pages": len(images),
            "v": f"{item.stat().st_mtime_ns:x}",      # changes when the folder changes: keeps the cover fresh
            "meta": gallery_meta.brief(gallery_meta.read(item)),     # from meta.json; None for manga without one
        })
      return {"name": folder.name, "manga": manga}

    def _manga(self, author, manga):
      folder = self._require_manga(author, manga)
      pages = scan_pages(folder)
      return {
          "author": author,
          "title": folder.name,
          "version": version_of(folder),
          "meta": gallery_meta.read(folder),        # the full gallery information, or None
          "pages": [{"chapter": p["chapter"], "w": p["w"], "h": p["h"]} for p in pages],
      }

    def _thumb(self, author, manga):
      if manga:
        source = manga_thumb_source(self._require_manga(author, manga))
      else:
        folder = find_author(manga_root, author or "")
        if folder is None:
          raise LookupError
        source = author_thumb_source(folder)
      if source is None:
        raise LookupError
      self._send(200, make_thumb(source), "image/jpeg", "max-age=3600")

    def _page_thumb(self, author, manga, index):
      files = [p["file"] for p in scan_pages(self._require_manga(author, manga))]
      i = int(index)
      if not 0 <= i < len(files):
        raise LookupError
      self._send(200, make_thumb(files[i]), "image/jpeg", "max-age=3600")

    def _image(self, author, manga, index):
      files = [p["file"] for p in scan_pages(self._require_manga(author, manga))]
      i = int(index)
      if not 0 <= i < len(files):
        raise LookupError
      file = files[i]
      kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
      self._send(200, file.read_bytes(), kind, "max-age=3600")

  return Handler


def start_server(manga_root, port=0):
  """Start the library on a local port (0 = any free one). Returns (server, url)."""
  # 127.0.0.1 only: nothing outside this computer can reach it.
  server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Path(manga_root)))
  server.daemon_threads = True
  threading.Thread(target=server.serve_forever, daemon=True).start()
  return server, f"http://127.0.0.1:{server.server_address[1]}/"