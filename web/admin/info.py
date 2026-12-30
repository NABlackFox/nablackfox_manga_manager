"""Admin page: fill in the information of manga that are already here. The page asks for one manga after the other, so it ends
when the page is closed, and the library is free for other changes while the site is asked."""
import time

from core.files import list_subfolders
from core.manga.info import ALL, MISSING, NO_MAKER, apply_info, number_of, plan_info
from core.site.connection import SiteError
from core.site.info import EVERY_SECONDS
from core.site.search import TooFast
from web.download.download import WHY_NO_PREVIEW
from web.shared.requests import ActionError, find_manga

BUSY_SECONDS = 3                    # how long to wait when another change is running
WHY = {
    **WHY_NO_PREVIEW,
    "off": "You are not connected. Press Connect on the Download page first.",
    "no_key": "There is no API key yet. See the Download page.",
    "unreachable": "The site could not be reached. Connect again on the Download page.",
}


def info_plan(request):
  """The manga that can be filled in, and about how long it takes."""
  which, authors = request.data.get("which"), list_subfolders(request.root)
  if which == "author":
    which, authors = ALL, [folder for folder in authors if folder.name == request.data.get("author")]
    if not authors:
      raise ActionError("Choose one of your author folders.")
  elif which not in (MISSING, NO_MAKER):
    raise ActionError("Bad request.")
  with request.jobs.gate.reading():
    plan = plan_info(authors, which)
  return {"manga": [{"author": folder.parent.name, "name": folder.name} for folder in plan.folders],
          "no_number": plan.no_number, "broken": plan.broken, "seconds": round(len(plan.folders) * EVERY_SECONDS)}


def info_run(request):
  """One manga, ?a=..&m=... Returns one of
  {"done": "filled", "same" (nothing new) or "gone" (not on the site)}, {"done": "failed", "why": text} when only this manga has
  a problem, or {"wait": seconds, "why": text}: ask again then. An error means that the next manga would not work either.
  """
  if request.jobs.busy:
    return _wait(BUSY_SECONDS, "Waiting until another change is finished.")
  with request.jobs.gate.reading():
    folder = find_manga(request)
    number = number_of(folder) if folder else None
  if number is None:
    return _failed("it is not there any more" if folder is None else "it has no gallery number, or its meta.json is broken")
  try:
    info = request.downloader.info.get(number)
  except TooFast as limit:
    return _wait(limit.seconds, "Waiting, because you are searching on the Download page.")
  except SiteError as error:
    if error.more.get("status") == 404:
      return {"done": "gone"}
    raise ActionError(WHY[error.state], 502) from None

  for _ in range(20):                          # the answer is here, so a short change of somebody else is waited for
    if not request.jobs.busy:
      break
    time.sleep(0.25)
  else:
    return _wait(BUSY_SECONDS, "Waiting until another change is finished.")
  with request.jobs.change():
    folder = find_manga(request)               # again: it may have been renamed or deleted while the site was asked
    if folder is None:
      return _failed("it is not there any more")
    try:
      return {"done": "filled" if apply_info(folder, info) else "same"}
    except OSError as error:
      return _failed(f"it could not be saved: {error}")


def _wait(seconds, why):
  return {"wait": seconds, "why": why}


def _failed(why):
  return {"done": "failed", "why": why}
