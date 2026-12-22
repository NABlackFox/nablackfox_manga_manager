"""Searching the site. What comes back is from the internet: every value is checked for its type and length."""
import re
import threading
import time
from collections import OrderedDict, deque

from core.site.connection import SiteError

PER_MINUTE = 12                     # searches and previews together, the site's limit is not documented
REMEMBER_SECONDS = 600
MAX_REMEMBERED = 60
MAX_TEXT = 200
MAX_HIDDEN = 50
KINDS = {"artist": 'artist:"{}"', "group": 'group:"{}"', "text": '"{}"'}
LANGUAGES = {12227: "english", 6346: "japanese", 29963: "chinese"}       # the numbers of these tags on the site


class TooFast(Exception):
  """Our own limit, so the site never has to say it. seconds: how long to wait."""

  def __init__(self, seconds):
    super().__init__(seconds)
    self.seconds = seconds


class Pace:
  """Counts the questions to the site. Searches and previews share one."""

  def __init__(self):
    self._lock = threading.Lock()
    self._asked = deque()           # when the last questions were asked

  def count(self):
    """One more question. Raises TooFast when there were too many in the last minute."""
    with self._lock:
      now = time.monotonic()
      while self._asked and now - self._asked[0] >= 60:
        self._asked.popleft()
      if len(self._asked) >= PER_MINUTE:
        raise TooFast(int(60 - (now - self._asked[0])) + 1)
      self._asked.append(now)


def _clean(text):
  """Words for a query. Quotes would end the name too early, and strange characters mean nothing to the site."""
  return " ".join(re.sub(r'["\\\x00-\x1f]', " ", text).split())[:MAX_TEXT]


def hidden_tags(text):
  """'some tag, 12345' -> (names, numbers)"""
  words = [word for word in map(_clean, re.split(r"[,\n]", text)) if word][:MAX_HIDDEN]
  return ([word for word in words if not word.isdecimal()], {int(word) for word in words if word.isdecimal() and len(word) < 12})


def query_for(text, kind, names):
  """What the site is asked, or "" when there is nothing to search. The site itself leaves the named tags out."""
  text = _clean(text)
  return " ".join([KINDS[kind].format(text)] + [f'-tag:"{name}"' for name in names]) if text else ""


def _number(value):
  return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _manga(item):
  if not isinstance(item, dict) or not _number(item.get("id")):
    return None
  titles = [" ".join(t.split())[:400] for t in (item.get("english_title"), item.get("japanese_title")) if isinstance(t, str) and t.strip()]
  tags = item.get("tag_ids")
  tags = {tag for tag in tags if isinstance(tag, int)} if isinstance(tags, list) else set()
  return {
      "id": item["id"], "title": titles[0] if titles else f"#{item['id']}", "pages": _number(item.get("num_pages")),
      "favorites": _number(item.get("num_favorites")), "thumbnail": item.get("thumbnail"),
      "tags": tags, "language": next((name for number, name in LANGUAGES.items() if number in tags), None),
      "blacklisted": item.get("blacklisted") is True,
  }


class Search:
  def __init__(self, site, pace):
    self._site, self._pace = site, pace
    self._lock = threading.Lock()
    self._remembered = OrderedDict()       # (query, page) -> (when, answer)

  def page(self, query, page):
    """{"manga": [...], "pages": how many pages there are, "total": number or None}. Raises SiteError or TooFast."""
    with self._lock:
      when, answer = self._remembered.get((query, page), (0, None))
      if answer and time.monotonic() - when < REMEMBER_SECONDS:
        return answer
      if not self._site.connected:
        raise SiteError(self._site.view()["state"])
      self._pace.count()
    raw = self._site.get("/search", query=query, sort="date", page=page)
    if not isinstance(raw, dict) or not isinstance(raw.get("result"), list):
      raise SiteError("problem")
    answer = {"manga": [manga for manga in map(_manga, raw["result"]) if manga], "pages": _number(raw.get("num_pages")),
              "total": _number(raw.get("total")) or None}
    with self._lock:
      self._remembered[query, page] = (time.monotonic(), answer)
      self._remembered.move_to_end((query, page))
      while len(self._remembered) > MAX_REMEMBERED:
        self._remembered.popitem(last=False)
    return answer
