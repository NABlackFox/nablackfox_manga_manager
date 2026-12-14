"""What the web pages can ask the server to do, one function per address.

READS answer a GET and never change anything. ACTIONS answer a POST. Every function gets a Request and returns
what is sent back as JSON; an ActionError becomes a message on the page.
"""
from collections import namedtuple

from send2trash import send2trash

from terminal.author_menu.shared import merge_service
from web.admin import add_chapters, convert, edit, zips
from web.admin.jobs import ActionError
from web.library.library import find_author, require_manga
from web.reader import chapters as chapter_edit

# root: the library folder, query: the ?a=..&m=.. part, data: the JSON that was sent, jobs: see jobs.py
Request = namedtuple("Request", "root query data jobs")


def author_of(request):
  folder = find_author(request.root, request.query.get("a") or "")
  if folder is None:
    raise ActionError("That author folder no longer exists.", 404)
  return folder


# ---------- jobs ----------

def job_status(request):
  job = request.jobs.job
  return {"job": job.view(int(request.query.get("from", 0))) if job else None}


def job_stop(request):
  request.jobs.stop()
  return {}


# ---------- library and author page ----------

def manga_delete(request):
  """To the recycle bin (never erased)."""
  folder = require_manga(request)
  try:
    send2trash(str(folder))
  except Exception as exc:
    raise ActionError(f"Could not move it to the recycle bin: {exc}", 500) from exc
  return {"deleted": folder.name}


def merge_plan(request):
  try:
    return merge_service.preview(author_of(request), request.data.get("names"))
  except merge_service.MergeError as exc:
    raise ActionError(str(exc)) from exc


def merge_run(request):
  try:
    return merge_service.execute(author_of(request), request.data.get("names"))
  except merge_service.MergeError as exc:
    raise ActionError(str(exc)) from exc


# ---------- reader: + Chapter ----------

def _chapter(request, do_it):
  folder = require_manga(request)
  try:
    plan = chapter_edit.plan_new_chapter(folder, int(request.data["index"]))
    if do_it:
      chapter_edit.apply(plan)
  except chapter_edit.MarkError as exc:
    raise ActionError(str(exc), 409) from exc
  return {"lines": plan.lines, "inside": plan.inside is not None}


def chapter_plan(request):
  return _chapter(request, do_it=False)


def chapter_mark(request):
  return _chapter(request, do_it=True)


# ---------- edit page ----------

def edit_view(request):
  """The manga itself, plus the folders that can be put into it when it is a merged one."""
  answer = edit.view(request)
  answer["others"] = add_chapters.others(require_manga(request)) if answer["merged"] else []
  return answer


READS = {
    "/api/job": job_status,
    "/api/admin/downloads": zips.downloads,
    "/api/admin/waiting": zips.waiting,
    "/api/edit": edit_view,
}

# address: (function, does it change the library?)  A change runs alone; one that starts a job takes its own turn.
ACTIONS = {
    "/api/job/stop": (job_stop, False),
    "/api/admin/author": (zips.create_author, True),
    "/api/admin/grab": (zips.start_grab, False),
    "/api/admin/unzip": (zips.start_unzip, False),
    "/api/admin/convert": (convert.start_convert, False),
    "/api/edit/marker/plan": (edit.marker_plan, False),
    "/api/edit/marker/run": (edit.marker_run, True),
    "/api/edit/chapters/plan": (add_chapters.chapters_plan, False),
    "/api/edit/chapters/run": (add_chapters.chapters_run, True),
    "/api/edit/delete/plan": (edit.delete_plan, False),
    "/api/edit/delete/run": (edit.delete_run, True),
    "/api/manga/delete": (manga_delete, True),
    "/api/merge/plan": (merge_plan, False),
    "/api/merge/run": (merge_run, True),
    "/api/chapter/plan": (chapter_plan, False),
    "/api/chapter/mark": (chapter_mark, True),
}
