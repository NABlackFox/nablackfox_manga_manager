"""What every function behind an address gets, and how it finds the author and manga that are meant.

Names that come from the browser are only compared with the names of real folders. They are never used as a path, so a
request can never point outside the library.
"""
import hashlib
from collections import namedtuple

from core.files import list_images, list_subfolders

# root: the library folder, query: the ?a=..&m=.. part, data: the JSON that was sent, jobs: see jobs.py
Request = namedtuple("Request", "root query data jobs")


class ActionError(Exception):
  """Something the page can show to the user as it is."""

  def __init__(self, message, status=400):
    super().__init__(message)
    self.status = status


def find_author(request):
  """The author folder of ?a=..., or None."""
  return next((f for f in list_subfolders(request.root) if f.name == request.query.get("a")), None)


def find_manga(request):
  """The manga folder of ?a=...&m=..., or None."""
  author = find_author(request)
  if author is None:
    return None
  return next((f for f in list_subfolders(author) if f.name == request.query.get("m")), None)


def require_author(request):
  folder = find_author(request)
  if folder is None:
    raise ActionError("That author folder no longer exists.", 404)
  return folder


def require_manga(request):
  folder = find_manga(request)
  if folder is None:
    raise ActionError("That manga no longer exists.", 404)
  return folder


def version_of(folder):
  """Short text that changes whenever the pages of a folder change (names, order or contents).

  It goes into the image addresses, so the browser never shows an old picture for a page number, and edits
  send it back, see unchanged_manga.
  """
  state = [(f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in list_images(folder)]
  return hashlib.sha1(repr(state).encode("utf-8", "replace")).hexdigest()[:12]


def unchanged_manga(request):
  """The manga folder, if it still looks like it did when the page was loaded. So an edit can never hit a wrong page."""
  folder = require_manga(request)
  if request.data.get("version") != version_of(folder):
    raise ActionError("This manga was changed since the page was opened. Reload the page and try again.", 409)
  return folder
