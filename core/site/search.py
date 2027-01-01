"""Searching the site, and its newest manga. What comes back is from the internet: every value is checked for its type and length."""
import re
import threading
import time
from collections import OrderedDict, deque

from core.site.connection import SiteError

PER_MINUTE = 12                     # searches and previews together. The site allows 20 searches
SPARE = 4                           # of these are left for the user while something long is asking, see Pace.slowly
EVERY_SECONDS = 7.5                 # between two questions of something long, so at most 8 in a minute
RECENT_PER_PAGE = 100               # the most the site allows. A search always gives 25
REMEMBER_SECONDS = 600
MAX_REMEMBERED = 60
MAX_TEXT = 200
MAX_TYPED = 500                     # a search in the language of the site
MAX_HIDDEN = 50
KINDS = {"artist": 'artist:"{}"', "group": 'group:"{}"', "text": '"{}"', "site": "{}"}       # site: typed in its own language
ANY = "pages:>0"                    # true for every manga: a search with nothing but tags to leave out may not be allowed
SORTS = ("date", "popular", "popular-month", "popular-week", "popular-today")
LANGUAGES = {12227: "english", 6346: "japanese", 29963: "chinese"}       # the numbers of these tags on the site


class TooFast(Exception):
  """Our own limit, so the site never has to say it. seconds: how long to wait."""

  def __init__(self, seconds):
    super().__init__(seconds)
    self.seconds = seconds


class Pace:
  """Counts the questions to the site. Everything that asks it shares one, only the downloads and the suggestions have their own."""

  def __init__(self, per_minute=None):
    self._per_minute = per_minute   # None: PER_MINUTE
    self._lock = threading.Lock()
    self._asked = deque()           # when the last questions were asked
    self._turn = threading.Lock()
    self._next = 0.0

  def slowly(self):
    """count() for long work that nobody waits for (info.py, new_manga.py). It can take hours, so it waits until it is its
    turn, one after the other, also when two pages are open. And it always leaves some questions for the user."""
    with self._turn:
      time.sleep(max(0, self._next - time.monotonic()))
      self.count(spare=SPARE)
      self._next = time.monotonic() + EVERY_SECONDS

  def count(self, spare=0):
    """One more question. Raises TooFast when there were too many in the last minute. spare: leave so many of them for others."""
    with self._lock:
      now = time.monotonic()
      while self._asked and now - self._asked[0] >= 60:
        self._asked.popleft()
      allowed = (self._per_minute or PER_MINUTE) - spare
      if len(self._asked) >= allowed:
        raise TooFast(int(60 - (now - self._asked[len(self._asked) - allowed])) + 1)
      self._asked.append(now)


def clean_words(text):
  """Words for a query. Quotes would end the name too early, and strange characters mean nothing to the site."""
  return " ".join(re.sub(r'["\\\x00-\x1f]', " ", text).split())[:MAX_TEXT]


def _typed(text):
  """A search as it was typed, like tag:"two words" -artist:name pages:>20. Only repaired where the site could not read it."""
  text = " ".join(re.sub(r"[\\\x00-\x1f]", " ", text).split())[:MAX_TYPED].rstrip()
  if text.count('"') % 2:                    # the last quote was not closed
    text += '"'
  return text if re.search(r"\w", text) else ""


def hidden_tags(text):
  """'some tag, 12345' -> (names, numbers)"""
  words = [word for word in map(clean_words, re.split(r"[,\n]", text)) if word][:MAX_HIDDEN]
  return ([word for word in words if not word.isdecimal()], {int(word) for word in words if word.isdecimal() and len(word) < 12})


def query_for(text, kind, names, language=""):
  """What the site is asked, or "" when there is nothing to search. The site itself leaves the named tags out."""
  if kind == "site":
    text = _typed(text)
    terms = re.findall(r'(?:"[^"]*"|[^\s"])+', text)
    if any(term.lower().startswith("language:") for term in terms):
      language = ""                          # the typed one counts
    if terms and not language and all(term.startswith("-") for term in terms):
      text = f"{ANY} {text}"
  else:
    text = clean_words(text)
  return " ".join([KINDS[kind].format(text), *_in(language), *_without(names)]) if text else ""


def recent_query(language, names):
  """The search for the newest manga in one language, or without some tags. "" when all are wanted."""
  if not language and not names:
    return ""
  return " ".join([*(_in(language) or [ANY]), *_without(names)])


def _in(language):
  return [f"language:{language}"] if language else []


def _without(names):
  return [f'-tag:"{name}"' for name in names]


def whole_number(value):
  return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _manga(item):
  if not isinstance(item, dict) or not whole_number(item.get("id")):
    return None
  titles = [" ".join(t.split())[:400] for t in (item.get("english_title"), item.get("japanese_title")) if isinstance(t, str) and t.strip()]
  tags = item.get("tag_ids")
  tags = {tag for tag in tags if isinstance(tag, int)} if isinstance(tags, list) else set()
  return {
      "id": item["id"], "title": titles[0] if titles else f"#{item['id']}", "pages": whole_number(item.get("num_pages")),
      "favorites": whole_number(item.get("num_favorites")), "thumbnail": item.get("thumbnail"),
      "tags": tags, "language": next((name for number, name in LANGUAGES.items() if number in tags), None),
      "blacklisted": item.get("blacklisted") is True,
  }


class Search:
  def __init__(self, site, pace):
    self._site, self._pace = site, pace
    self._lock = threading.Lock()
    self._remembered = OrderedDict()       # (query, sort, page) -> (when, answer)

  def page(self, query, page, sort="date", slowly=False):
    """{"manga": [...], "pages": how many pages there are, "total": number or None}. Raises SiteError or TooFast.

    sort: one of SORTS, "date" is the newest first. slowly: part of long work, see Pace.
    """
    key = query, sort, page
    with self._lock:
      when, answer = self._remembered.get(key, (0, None))
      if answer and time.monotonic() - when < REMEMBER_SECONDS:
        return answer
    answer = self._ask("/search", slowly, query=query, sort=sort, page=page)
    with self._lock:
      self._remembered[key] = (time.monotonic(), answer)
      self._remembered.move_to_end(key)
      while len(self._remembered) > MAX_REMEMBERED:
        self._remembered.popitem(last=False)
    return answer

  def recent(self, query, page):
    """The newest manga of the whole site, like page(). query: from recent_query.

    Never remembered. New ones move all others down, so a new page 1 followed by an old page 2 would leave some out.
    """
    if query:
      return self._ask("/search", query=query, sort="date", page=page)
    return self._ask("/galleries", page=page, per_page=RECENT_PER_PAGE)

  def _ask(self, path, slowly=False, **params):
    if not self._site.connected:
      raise SiteError(self._site.view()["state"])
    if slowly:
      self._pace.slowly()
    else:
      self._pace.count()
    raw = self._site.get(path, **params)
    if not isinstance(raw, dict) or not isinstance(raw.get("result"), list):
      raise SiteError("problem")
    return {"manga": [manga for manga in map(_manga, raw["result"]) if manga], "pages": whole_number(raw.get("num_pages")),
            "total": whole_number(raw.get("total")) or None}
