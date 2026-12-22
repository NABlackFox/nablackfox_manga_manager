"""The small pictures of all pages of a found manga, to see what is in it before it is downloaded.

Only the small ones: the address of a full page is not even remembered. They are fetched and kept like the covers, see covers.py.
"""
import threading
from collections import OrderedDict

from core.site.connection import SiteError
from core.site.covers import MAX_KNOWN, clean_path

MAX_REMEMBERED = 60                 # page lists
MAX_PAGES = 5000                    # of one manga


class Previews:
  def __init__(self, site, covers, pace):
    self._site, self._covers, self._pace = site, covers, pace
    self._lock = threading.Lock()
    self._found = OrderedDict()     # gallery id -> None: only these can be asked for
    self._lists = OrderedDict()     # gallery id -> [path of the small picture, or "" when there is none]

  def remember(self, gallery_id):
    """A search found this manga."""
    with self._lock:
      self._found[gallery_id] = None
      self._found.move_to_end(gallery_id)
      while len(self._found) > MAX_KNOWN:
        self._found.popitem(last=False)

  def pages(self, gallery_id):
    """For every page: is there a small picture? Raises LookupError for a manga no search found, SiteError or TooFast."""
    with self._lock:
      if gallery_id not in self._found:
        raise LookupError
      paths = self._lists.get(gallery_id)
      if paths is not None:
        self._lists.move_to_end(gallery_id)
    if paths is None:
      paths = self._ask(gallery_id)
    return [bool(path) for path in paths]

  def get(self, gallery_id, number):
    """(bytes, content type) of page 1, 2, 3 ... Raises LookupError when there is none, or pages() was not asked before."""
    with self._lock:
      paths = self._lists.get(gallery_id, [])
    if not 1 <= number <= len(paths):
      raise LookupError
    return self._covers.picture((gallery_id, number), paths[number - 1])

  def _ask(self, gallery_id):
    if not self._site.connected:
      raise SiteError(self._site.view()["state"])
    self._pace.count()
    self._covers.know_servers()
    answer = self._site.get(f"/galleries/{gallery_id}")
    pages = answer.get("pages") if isinstance(answer, dict) else None
    if not isinstance(pages, list) or not pages:
      raise SiteError("problem")
    paths = [clean_path(page.get("thumbnail")) if isinstance(page, dict) else "" for page in pages[:MAX_PAGES]]
    with self._lock:
      self._lists[gallery_id] = paths
      while len(self._lists) > MAX_REMEMBERED:
        self._lists.popitem(last=False)
    return paths
