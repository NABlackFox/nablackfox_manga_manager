"""Edit page: change the chapters and pages of one manga (same code as the terminal's author menu)."""
from core.chapters.kind import plan_kind
from core.chapters.marker import marker_text, plan_marker
from core.chapters.marks import apply_marks
from core.chapters.merged_folder import chapters_in_name, editable_chapters
from core.chapters.renumber import apply_plan
from core.manga import delete_pages
from core.pages import MangaPages, parse_page
from web.admin import rearrange
from web.admin.replace_chapter import others
from web.library import meta as gallery_meta
from web.shared.requests import ActionError, require_manga, unchanged_manga, version_of


def view(request):
  """Everything the page shows: the pages in reading order and where each chapter starts."""
  folder = require_manga(request)
  manga = MangaPages(folder)
  listed = []
  for file in manga.images:            # same order as /pthumb?i=0, 1, 2 ...
    number = (parse_page(file) or (None, None))[0]
    listed.append({"name": file.name, "number": number, "chapter": manga.chapter_of(file)})
  merged = chapters_in_name(folder) is not None
  return {
      "title": folder.name,
      "version": version_of(folder),
      "meta": gallery_meta.read(folder),       # title, tags and facts from the meta.json, or None
      "merged": merged,
      # a folder without "Chapters 1-N" offers one chapter more than it has, so a first marker can be set
      "chapters": [{"chapter": n, "starts": [number for number, _file in manga.markers.get(n, [])]}
                   for n in editable_chapters(manga)] if manga.numbered else [],
      "pages": listed,
      "rearrange": rearrange.rows(manga),
      "others": others(folder) if merged else [],       # the folders that can hold a new version of a chapter
  }


def _whole(value, message):
  if isinstance(value, bool) or not isinstance(value, int):
    raise ActionError(message)
  return value


# ---------- chapter markers ----------

def _chapter(request, manga):
  """The chapter the page means, 2 or 2.5."""
  chapter = request.data.get("chapter")
  if isinstance(chapter, bool) or not isinstance(chapter, (int, float)):
    raise ActionError("Choose a chapter.")
  found = next((number for number in editable_chapters(manga) if number == chapter), None)
  if found is None:
    raise ActionError("That chapter does not exist.")
  return found


def _marker(request, do_it):
  """lines: what changes, old_names: how many file names lose an old chapter marker (see core/chapters/marks.py)."""
  manga = MangaPages(unchanged_manga(request))
  chapter = _chapter(request, manga)
  start = _whole(request.data.get("start"), "Enter a page number.")
  try:
    marks = plan_marker(manga, chapter, start)
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc
  if marks is None:
    raise ActionError(f"Chapter {chapter} already starts at page {start}.", 409)
  if do_it:
    try:
      apply_marks(manga, marks)
    except OSError as exc:
      raise ActionError(f"Could not save the chapters ({exc}). Everything was rolled back.", 500) from exc
  return {"lines": [marker_text(manga, chapter, start)], "old_names": len(manga.plain_renames())}


def marker_plan(request):
  return _marker(request, do_it=False)


def marker_run(request):
  return _marker(request, do_it=True)


# ---------- sub chapters ----------

def _kind(request):
  """Make a chapter a sub chapter (sub: true) or a full one. See core/chapters/kind.py."""
  folder, sub = unchanged_manga(request), request.data.get("sub")
  chapter = _chapter(request, MangaPages(folder))
  if not isinstance(sub, bool):
    raise ActionError("Choose full chapter or sub chapter.")
  try:
    return plan_kind(folder, chapter, sub)
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc


def kind_plan(request):
  """number: what the chapter is called afterwards, name: the new folder name or None, taken: the name it cannot get.

  lines and old_names: the same as for a marker.
  """
  plan = _kind(request)
  return {"number": plan.number, "lines": [f"Chapter {old} becomes Chapter {new}" for old, new in plan.moved],
          "old_names": len(plan.manga.plain_renames()),
          "name": plan.renamed_folder.name if plan.renamed_folder else None, "taken": plan.name_taken}


def kind_run(request):
  plan = _kind(request)
  try:
    rename_error = apply_plan(plan)
  except OSError as exc:
    raise ActionError(f"Could not save the chapters ({exc}). Everything was rolled back.", 500) from exc
  renamed = plan.renamed_folder is not None and rename_error is None
  return {"name": (plan.renamed_folder if renamed else plan.manga.folder).name,
          "warning": f"The chapters were changed, but the folder could not be renamed ({rename_error})." if rename_error else ""}


# ---------- delete pages ----------

def _delete(request, do_it):
  folder = unchanged_manga(request)
  numbers = request.data.get("numbers")
  if not isinstance(numbers, list) or not numbers:
    raise ActionError("Select at least one page.")
  numbers = {_whole(number, "Invalid page number.") for number in numbers}
  manga = MangaPages(folder)
  if missing := sorted(numbers - set(manga.pages)):
    raise ActionError(f"There is no page {missing[0]} in this manga.", 409)
  if manga.doubles:
    raise ActionError(f"Page {manga.doubles[0]} exists more than once (different extensions). Fix that before deleting pages.", 409)
  if len(numbers) == len(manga.images):
    raise ActionError("These are all the pages. To remove the whole manga, use Delete on its own page.")
  if do_it:
    try:
      deleted, remaining, recycle_error = delete_pages.delete_and_renumber(folder, numbers)
    except (OSError, ValueError) as exc:
      raise ActionError(f"Deleting failed: {exc}. Everything was put back; check the folder before trying again.", 500) from exc
    warning = (f"The pages could not be moved to the recycle bin ({recycle_error}). They are in the hidden folder "
               f"{delete_pages.STAGING_NAME} inside this manga.") if recycle_error else ""
    return {"deleted": deleted, "remaining": remaining, "warning": warning}
  return {"remaining": len(manga.pages) - len(numbers), "gone": delete_pages.emptied_chapters(manga, numbers)}


def delete_plan(request):
  return _delete(request, do_it=False)


def delete_run(request):
  return _delete(request, do_it=True)
