"""The small pictures of all pages of a found manga, to see what is in it before it is downloaded, and who made it.

Only the small ones: the address of a full page is not even remembered. They are fetched and kept like the covers, see covers.py.
"""
import re
import threading
from collections import OrderedDict

from core.site.connection import SiteError
from core.site.covers import MAX_KNOWN, clean_path
from core.site.search import clean_words
from core.zips.author_match import names_in_title, normalize_name

MAX_REMEMBERED = 60                 # manga whose pages and names are known
MAX_PAGES = 5000                    # of one manga
MAX_NAMES = 30                      # artists, and as many groups
MAX_TITLE = 400                     # letters


class Previews:
  def __init__(self, site, covers, pace):
    self._site, self._covers, self._pace = site, covers, pace
    self._lock = threading.Lock()
    self._found = OrderedDict()     # gallery id -> None: only these can be asked for
    self._lists = OrderedDict()     # gallery id -> ([path of the small picture, or "" when there is none], names)

  def remember(self, gallery_id):
    """A search found this manga."""
    with self._lock:
      self._found[gallery_id] = None
      self._found.move_to_end(gallery_id)
      while len(self._found) > MAX_KNOWN:
        self._found.popitem(last=False)

  def about(self, gallery_id):
    """{"pages": [is there a small picture of page 1, of page 2, ...], "artists": [name], "groups": [name],
    "from_title": [name that only the title has]}

    Raises LookupError for a manga no search found, SiteError or TooFast.
    """
    with self._lock:
      if gallery_id not in self._found:
        raise LookupError
      known = self._lists.get(gallery_id)
      if known:
        self._lists.move_to_end(gallery_id)
    paths, names = known or self._ask(gallery_id)
    return {"pages": [bool(path) for path in paths], **names}

  def get(self, gallery_id, number):
    """(bytes, content type) of page 1, 2, 3 ... Raises LookupError when there is none, or about() was not asked before."""
    with self._lock:
      paths, _ = self._lists.get(gallery_id, ([], {}))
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
    names = {"artists": _names(answer.get("tags"), "artist"), "groups": _names(answer.get("tags"), "group")}
    names["from_title"] = _title_names(answer.get("title"), names["artists"], names["groups"])
    with self._lock:
      self._lists[gallery_id] = paths, names
      while len(self._lists) > MAX_REMEMBERED:
        self._lists.popitem(last=False)
    return paths, names


def _names(tags, kind):
  """The names of the tags of one kind, in the form a search takes."""
  tags = tags if isinstance(tags, list) else []
  names = [clean_words(tag["name"]) for tag in tags if isinstance(tag, dict) and tag.get("type") == kind and isinstance(tag.get("name"), str)]
  return list(dict.fromkeys(name for name in names if name))[:MAX_NAMES]


def _title_names(titles, artists, groups):
  """The names in the title that are in no tag. A new upload often has no tag for its artist or group yet."""
  if artists and groups or not isinstance(titles, dict):
    return []
  known = {normalize_name(name) for name in artists + groups}
  for title in (titles.get("english"), titles.get("japanese")):
    names = names_in_title(title.strip()[:MAX_TITLE]) if isinstance(title, str) else []
    if names:
      names = [clean_words(name) for part in names for name in re.split("[,、]", part)]      # "[Group (Artist, Other)]"
      return list(dict.fromkeys(name for name in names if name and normalize_name(name) not in known))[:MAX_NAMES]
  return []
