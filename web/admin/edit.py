"""Edit page: change the chapters and pages of one manga (same code as the terminal's author menu)."""
from terminal.author_menu.chapter_marker import chapter_marker
from terminal.author_menu.shared import merged_folder
from terminal.shared.utils import list_images, parse_page
from web.admin.jobs import ActionError
from web.library.library import require_manga, version_of


def view(request):
  """Everything the page shows: the pages in reading order and where each chapter starts."""
  folder = require_manga(request)
  pages, markers = merged_folder.read_pages(folder)
  listed = []
  for file in list_images(folder):            # same order as /pthumb?i=0, 1, 2 ...
    number, chapter = parse_page(file) or (None, None)
    listed.append({"name": file.name, "number": number, "chapter": chapter})
  return {
      "title": folder.name,
      "version": version_of(folder),
      "merged": merged_folder.merged_chapter_count(folder) is not None,
      # a folder without "Chapters 1-N" offers one chapter more than it has, so a first marker can be set
      "chapters": [{"chapter": n, "starts": [number for number, _file in markers.get(n, [])]}
                   for n in range(1, merged_folder.marker_chapter_count(folder, markers) + 1)] if pages else [],
      "pages": listed,
  }


def _unchanged(request):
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
  folder = _unchanged(request)
  chapter = _whole(request.data.get("chapter"), "Choose a chapter.")
  start = _whole(request.data.get("start"), "Enter a page number.")
  pages, markers = merged_folder.read_pages(folder)
  if not 1 <= chapter <= merged_folder.marker_chapter_count(folder, markers):
    raise ActionError("That chapter does not exist.")
  try:
    renames = chapter_marker.plan_marker(chapter, start, pages, markers)
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc
  if not renames:
    raise ActionError(f"Chapter {chapter} already starts at page {start}.", 409)
  if do_it:
    try:
      chapter_marker.apply_renames(renames)
    except OSError as exc:
      raise ActionError(f"Could not rename the pages ({exc}). Everything was rolled back.", 500) from exc
  return {"renames": [[source.name, target.name] for source, target in renames]}


def marker_plan(request):
  return _marker(request, do_it=False)


def marker_run(request):
  return _marker(request, do_it=True)
