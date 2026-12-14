"""Edit page: change the chapters and pages of one manga (same code as the terminal's author menu)."""
from core.chapters.marker import plan_marker
from core.chapters.merged_folder import chapters_in_name, editable_chapter_count
from core.manga import delete_pages
from core.pages import MangaPages, parse_page
from core.renames import rename_all
from web.admin.jobs import ActionError
from web.library.library import require_manga, version_of


def view(request):
  """Everything the page shows: the pages in reading order and where each chapter starts."""
  folder = require_manga(request)
  manga = MangaPages(folder)
  listed = []
  for file in manga.images:            # same order as /pthumb?i=0, 1, 2 ...
    number, chapter = parse_page(file) or (None, None)
    listed.append({"name": file.name, "number": number, "chapter": chapter})
  return {
      "title": folder.name,
      "version": version_of(folder),
      "merged": chapters_in_name(folder) is not None,
      # a folder without "Chapters 1-N" offers one chapter more than it has, so a first marker can be set
      "chapters": [{"chapter": n, "starts": [number for number, _file in manga.markers.get(n, [])]}
                   for n in range(1, editable_chapter_count(manga) + 1)] if manga.numbered else [],
      "pages": listed,
  }


def unchanged(request):
  """The manga folder, if it still looks like it did when the page was loaded."""
  folder = require_manga(request)
  if request.data.get("version") != version_of(folder):
    raise ActionError("This manga was changed since the page was opened. Reload the page and try again.", 409)
  return folder


def _whole(value, message):
  if isinstance(value, bool) or not isinstance(value, int):
    raise ActionError(message)
  return value


# ---------- chapter markers ----------

def _marker(request, do_it):
  folder = unchanged(request)
  chapter = _whole(request.data.get("chapter"), "Choose a chapter.")
  start = _whole(request.data.get("start"), "Enter a page number.")
  manga = MangaPages(folder)
  if not 1 <= chapter <= editable_chapter_count(manga):
    raise ActionError("That chapter does not exist.")
  try:
    renames = plan_marker(manga, chapter, start)
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc
  if not renames:
    raise ActionError(f"Chapter {chapter} already starts at page {start}.", 409)
  if do_it:
    try:
      rename_all(renames)
    except OSError as exc:
      raise ActionError(f"Could not rename the pages ({exc}). Everything was rolled back.", 500) from exc
  return {"renames": [[source.name, target.name] for source, target in renames]}


def marker_plan(request):
  return _marker(request, do_it=False)


def marker_run(request):
  return _marker(request, do_it=True)


# ---------- delete pages ----------

def _delete(request, do_it):
  folder = unchanged(request)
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
      raise ActionError(f"Deleting failed: {exc}. The old file names were put back; check the folder before trying again.", 500) from exc
    warning = (f"The pages could not be moved to the recycle bin ({recycle_error}). They are in the hidden folder "
               f"{delete_pages.STAGING_NAME} inside this manga.") if recycle_error else ""
    return {"deleted": deleted, "remaining": remaining, "warning": warning}
  return {"remaining": len(manga.pages) - len(numbers), "gone": delete_pages.emptied_chapters(manga, numbers)}


def delete_plan(request):
  return _delete(request, do_it=False)


def delete_run(request):
  return _delete(request, do_it=True)
