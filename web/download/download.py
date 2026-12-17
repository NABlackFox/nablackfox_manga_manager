"""The Download page: connect to the site, search, and show the covers. The work is done in core/site."""
from config import ZIP_SOURCE_FOLDER
from core.owned import Owned
from core.site.connection import Site, SiteError
from core.site.covers import Covers
from core.site.search import KINDS, Search, TooFast, hidden_tags, query_for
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


class Downloader:
  """Everything the Download page needs while the program runs. Does not connect by itself."""

  def __init__(self, key):
    self.site = Site(key)
    self.covers = Covers(self.site)
    self.search = Search(self.site)
    self.owned = Owned()

  def close(self):
    self.site.disconnect()
    self.covers.close_idle()


def state(request):
  return request.downloader.site.view()


def connect(request):
  request.downloader.site.connect()
  return state(request)


def disconnect(request):
  request.downloader.close()
  return state(request)


def search(request):
  """One page of results. Hidden ones are left out, but counted."""
  data, downloader = request.data, request.downloader
  text, kind, hide, page = data.get("text"), data.get("kind"), data.get("hide", ""), data.get("page", 1)
  if not isinstance(text, str) or kind not in KINDS or not isinstance(hide, str) or type(page) is not int or not 1 <= page <= MAX_PAGE:
    raise ActionError("Bad request.")
  names, numbers = hidden_tags(hide)
  query = query_for(text, kind, names)
  if not query:
    raise ActionError("Type a name first.")

  try:
    found = downloader.search.page(query, page)
    if found["manga"] and downloader.site.connected:
      downloader.covers.know_servers()
  except TooFast as limit:
    raise ActionError(f"That was a lot of searches in a short time. Wait {limit.seconds} seconds, so the site does not block you.", 429) from None
  except SiteError as error:
    raise ActionError(WHY[error.state], 502) from None

  with request.jobs.gate.reading():            # only for the library, not while the site is asked
    library = downloader.owned.in_library(request.root)
    zips = downloader.owned.in_zips(request.root, ZIP_SOURCE_FOLDER)
  shown = [manga for manga in found["manga"]
           if not manga["tags"] & numbers and not (data.get("account") is True and manga["blacklisted"])]
  return {
      "manga": [{
          "id": manga["id"], "title": manga["title"], "pages": manga["pages"], "favorites": manga["favorites"],
          "cover": downloader.covers.remember(manga["id"], manga["thumbnail"]),
          "have": "library" if manga["id"] in library else "zip" if manga["id"] in zips else None,
      } for manga in shown],
      "hidden": len(found["manga"]) - len(shown), "total": found["total"], "more": page < found["pages"],
  }


def cover(request):
  """(bytes, content type) of the cover of a found manga."""
  return request.downloader.covers.get(int(request.query.get("id", "")))
