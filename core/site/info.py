"""The information of one gallery (title, tags, likes ...) for the meta.json of a manga that is already here.

Slow on purpose: filling in a whole library can take hours, and there must always be room for the searches of the user.
"""
import threading
import time

from core.gallery_meta import MAX_TAGS
from core.site.connection import SiteError

EVERY_SECONDS = 7.5                 # so at most 8 in a minute
SPARE = 4                           # of the questions that search.PER_MINUTE allows, these are left for the user
MAX_TITLE = 400
MAX_NAME = 120


class Info:
  def __init__(self, site, pace):
    self._site, self._pace = site, pace
    self._turn = threading.Lock()              # one at a time, also when two pages are open
    self._next = 0.0

  def get(self, gallery_id):
    """The information, see clean(). Waits until it is its turn. Raises SiteError or TooFast."""
    with self._turn:
      if not self._site.connected:
        raise SiteError(self._site.view()["state"])
      time.sleep(max(0, self._next - time.monotonic()))
      self._pace.count(spare=SPARE)
      self._next = time.monotonic() + EVERY_SECONDS
      return clean(self._site.get(f"/galleries/{gallery_id}"), gallery_id)


def clean(answer, gallery_id):
  """The answer of the site in the form of a downloaded meta.json. Every value is checked, what is strange is left out."""
  if not isinstance(answer, dict) or answer.get("id") != gallery_id:
    raise SiteError("problem")
  titles = answer.get("title") if isinstance(answer.get("title"), dict) else {}
  tags = answer.get("tags") if isinstance(answer.get("tags"), list) else []
  info = {
      "title": {key: text for key in ("english", "japanese", "pretty") if (text := _text(titles.get(key), MAX_TITLE))},
      "upload_date": _number(answer.get("upload_date")),
      "num_pages": _number(answer.get("num_pages")),
      "num_favorites": _number(answer.get("num_favorites")),
      "scanlator": _text(answer.get("scanlator"), MAX_NAME),
      "tags": [{"id": tag["id"], "type": _text(tag.get("type"), 30), "name": _text(tag.get("name"), MAX_NAME)} for tag in tags
               if isinstance(tag, dict) and _number(tag.get("id")) and _text(tag.get("type"), 30) and _text(tag.get("name"), MAX_NAME)][:MAX_TAGS],
  }
  return {key: value for key, value in info.items() if value not in (None, "", [], {})}


def _text(value, limit):
  return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def _number(value):
  return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
