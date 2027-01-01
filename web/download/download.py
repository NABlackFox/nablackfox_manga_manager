"""The Download page: connect to the site, search or see the newest manga, show covers and previews, and download zips. The work is done in core/site."""
import config
from core.owned import Owned
from core.site.connection import Site, SiteError
from core.site.covers import Covers
from core.site.downloads import Downloads
from core.site.info import Info
from core.site.new_manga import new_manga, who_to_ask
from core.site.previews import Previews
from core.site.search import EVERY_SECONDS, KINDS, LANGUAGES, SORTS, Pace, Search, TooFast, hidden_tags, query_for, recent_query
from core.site.suggest import PER_MINUTE as SUGGESTIONS_PER_MINUTE, TAG_KINDS, Suggest
from web.shared.requests import ActionError

MAX_PAGE = 10000

WHY = {
    "off": "You are not connected. Press Connect first.",
    "connecting": "Still connecting, wait a moment.",
    "no_key": "There is no API key yet.",
    "unreachable": "The site could not be reached. Press Connect to try again.",
    "unsafe": "Stopped: this may not be the real site.",
    "bad_key": "The API key does not work.",
    "refused": "The site refused this search.",
    "busy": "The site says there were too many requests. Wait a while.",
    "problem": "The site has a problem with this search. Try again later.",
}

# where the sentence above is about a search
WHY_NO_PREVIEW = {
    **WHY,
    "refused": "The site refused to show this manga.",
    "problem": "The site has a problem with this manga. Try again later.",
}


class Downloader:
  """Everything the Download page needs while the program runs. Does not connect by itself."""

  def __init__(self, key):
    self.site = Site(key)
    self.covers = Covers(self.site)
    pace = Pace()
    self.search = Search(self.site, pace)
    self.suggest = Suggest(self.site, Pace(SUGGESTIONS_PER_MINUTE))
    self.previews = Previews(self.site, self.covers, pace)
    self.info = Info(self.site, pace)                       # for the Admin page
    self.owned = Owned()
    self.downloads = Downloads(self.site, config.DOWNLOAD_FOLDER)

  def disconnect(self):
    self.downloads.stop("off")
    self.site.disconnect()
    self.covers.close_idle()

  def close(self):
    self.disconnect()
    self.downloads.close()


def state(request):
  return request.downloader.site.view()


def connect(request):
  request.downloader.site.connect()
  return state(request)


def disconnect(request):
  request.downloader.disconnect()
  return state(request)


def _too_fast(limit):
  return ActionError(f"That was a lot of searches and previews in a short time. Wait {limit.seconds} seconds, so the site does not block you.", 429)


def _wanted(request):
  """(names of hidden tags, their numbers, page, language or "") of a search or the newest manga."""
  hide, page, language = request.data.get("hide", ""), request.data.get("page", 1), request.data.get("language", "")
  if not isinstance(hide, str) or type(page) is not int or not 1 <= page <= MAX_PAGE or language not in ("", *LANGUAGES.values()):
    raise ActionError("Bad request.")
  return *hidden_tags(hide), page, language


def search(request):
  """One page of results. Hidden ones are left out, but counted."""
  text, kind, sort = request.data.get("text"), request.data.get("kind"), request.data.get("sort", "date")
  if not isinstance(text, str) or not isinstance(kind, str) or kind not in KINDS or sort not in SORTS:
    raise ActionError("Bad request.")
  names, numbers, page, language = _wanted(request)
  query = query_for(text, kind, names, language)
  if not query:
    raise ActionError("Type a name first.")
  return _results(request, lambda *question: request.downloader.search.page(*question, sort), query, page, numbers)


def suggest(request):
  """Tags for what is being typed. The only question to the site that needs no click, and only while connected."""
  text, kind = request.data.get("text"), request.data.get("kind")
  if not isinstance(text, str) or kind is not None and kind not in TAG_KINDS:
    raise ActionError("Bad request.")
  try:
    return {"tags": request.downloader.suggest.tags(text, kind)}
  except TooFast as limit:
    raise _too_fast(limit) from None
  except SiteError as error:
    raise ActionError(WHY[error.state], 502) from None


def recent(request):
  """One page of the newest manga of the whole site, like search()."""
  names, numbers, page, language = _wanted(request)
  return _results(request, request.downloader.search.recent, recent_query(language, names), page, numbers)


def _results(request, ask, query, page, numbers):
  """What ask(query, page) finds, without the hidden ones, which of them are already here, and which are by an author who is."""
  downloader = request.downloader
  try:
    found = ask(query, page)
    if found["manga"] and downloader.site.connected:
      downloader.covers.know_servers()
  except TooFast as limit:
    raise _too_fast(limit) from None
  except SiteError as error:
    raise ActionError(WHY[error.state], 502) from None

  library, zips = _here(request)
  shown = _not_hidden(request, found["manga"], numbers)
  return {
      "manga": [{
          **_card(downloader, manga), "have": "library" if manga["id"] in library.ids else "zip" if manga["id"] in zips else None,
          "author": library.authors.of(manga["tags"], manga["title"]),        # the folder of an author who is in the library
      } for manga in shown],
      "hidden": len(found["manga"]) - len(shown), "total": found["total"], "more": page < found["pages"],
  }


def _here(request):
  """(the library, the numbers of the zips), see core/owned.py. Not while the site is asked: changes wait for this."""
  with request.jobs.gate.reading():
    return request.downloader.owned.library(request.root), request.downloader.owned.in_zips(request.root, config.ZIP_FOLDERS)


def _not_hidden(request, found, numbers):
  account = request.data.get("account") is True
  return [manga for manga in found if not manga["tags"] & numbers and not (account and manga["blacklisted"])]


def _card(downloader, manga):
  """What the page shows of a found manga. From now on it can be previewed and downloaded."""
  downloader.downloads.remember(manga["id"], manga["title"])
  downloader.previews.remember(manga["id"])
  return {"id": manga["id"], "title": manga["title"], "pages": manga["pages"], "favorites": manga["favorites"], "language": manga["language"],
          "cover": downloader.covers.remember(manga["id"], manga["thumbnail"])}


# ---------- new manga from my authors: the page asks for one author after the other, so it ends when the page is closed ----------

def authors_plan(request):
  """Who can be checked, who cannot, and about how long it takes. The site is not asked yet."""
  authors, unknown, searches = who_to_ask(_here(request)[0])
  return {"authors": authors, "unknown": unknown, "seconds": round(searches * EVERY_SECONDS)}


def authors_run(request):
  """One author. Returns what is not here yet, like search() and with "newer", or
  {"failed": text} when only this author has a problem, or {"wait": seconds}: ask again then.
  An error means that the next author would not work either.
  """
  author, downloader = request.data.get("author"), request.downloader
  names, numbers, _page, language = _wanted(request)
  if not isinstance(author, str):
    raise ActionError("Bad request.")
  library, zips = _here(request)
  if not library.authors.tags.get(author):
    return {"failed": "It is not in the library any more."}
  try:
    found, more = new_manga(downloader.search, library, zips, author, names, language)
    if found and downloader.site.connected:
      downloader.covers.know_servers()
  except TooFast as limit:
    return {"wait": limit.seconds}
  except SiteError as error:
    if error.state in ("refused", "problem"):
      return {"failed": WHY[error.state]}
    raise ActionError(WHY[error.state], 502) from None
  shown = _not_hidden(request, found.values(), numbers)
  return {"manga": [{**_card(downloader, manga), "have": None, "author": author, "newer": manga["newer"]} for manga in shown],
          "hidden": len(found) - len(shown), "more": more}


def cover(request):
  """(bytes, content type) of the cover of a found manga."""
  return request.downloader.covers.get(int(request.query.get("id", "")))


def preview(request):
  """Which pages of a found manga have a small picture, who made it, its tags, its date and its likes."""
  gallery_id = request.data.get("id")
  if type(gallery_id) is not int:
    raise ActionError("Bad request.")
  try:
    return request.downloader.previews.about(gallery_id)
  except LookupError:
    raise ActionError("Search for this manga again first.", 409) from None
  except TooFast as limit:
    raise _too_fast(limit) from None
  except SiteError as error:
    gone = error.more.get("status") == 404
    raise ActionError("The site does not have it any more." if gone else WHY_NO_PREVIEW[error.state], 502) from None


def thumb(request):
  """(bytes, content type) of the small picture of one page. preview() has to be asked first."""
  return request.downloader.previews.get(int(request.query.get("id", "")), int(request.query.get("page", "")))


# ---------- downloading ----------

def downloads(request):
  """The list with the state of every download."""
  return request.downloader.downloads.view()


def _connected(request):
  now = state(request)["state"]
  if now != "connected":
    raise ActionError(WHY[now], 409)


def add(request):
  ids = request.data.get("ids")
  if not isinstance(ids, list) or not ids or any(type(i) is not int for i in ids):
    raise ActionError("Select at least one manga.")
  _connected(request)
  if not request.downloader.downloads.add(ids):
    raise ActionError("These cannot be added. Search for them again, and clear the list when it is very long.", 409)
  return downloads(request)


def stop(request):
  request.downloader.downloads.stop()
  return downloads(request)


def resume(request):
  _connected(request)
  request.downloader.downloads.resume()
  return downloads(request)


def retry(request):
  _connected(request)
  if type(request.data.get("id")) is not int:
    raise ActionError("Bad request.")
  request.downloader.downloads.retry(request.data["id"])
  return downloads(request)


def clear(request):
  """Only takes them off the list, no file is deleted."""
  if request.data.get("state") not in ("saved", "failed"):
    raise ActionError("Bad request.")
  request.downloader.downloads.clear(request.data["state"])
  return downloads(request)
