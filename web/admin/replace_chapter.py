"""Edit page: replace one chapter of a merged manga by another version of it. See core/chapters/replace_chapter.py."""
from core.chapters import replace_chapter
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import chapters_in_name
from core.files import list_images, list_subfolders
from core.pages import MangaPages
from web.shared.requests import ActionError, unchanged_manga


def _plan(request):
  """Check what the page sent and turn it into a Change."""
  folder, name = unchanged_manga(request), request.data.get("folder")
  if chapters_in_name(folder) is None:
    raise ActionError("Only a chapter of a merged manga (its name ends in Chapters 1-N) can be replaced.")
  if not isinstance(name, str) or not name:
    raise ActionError("Choose the folder with the new version of the chapter.")
  new_folder = next((f for f in list_subfolders(folder.parent) if f != folder and f.name == name), None)
  if new_folder is None:
    raise ActionError(f"This folder no longer exists: {name}", 409)
  manga = MangaPages(folder)
  try:
    return replace_chapter.plan_replace(manga, new_folder, replace_chapter.parse_replace(manga, str(request.data.get("chapter"))))
  except NoPages as exc:
    raise ActionError(str(exc)) from exc
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc


def _span(word, first, last):
  return f"{word} {first}" if first == last else f"{word}s {first}-{last}"


def _lines(change):
  """What will happen, one sentence per line (the same facts the terminal shows before its question)."""
  splice, manga, new = change.splice, change.manga, len(change.splice.placements)
  lines = [f"Chapter {change.chapter}: {_span('page', splice.start, splice.end)} ({len(splice.removed)} pages) are taken out",
           f"Chapter {change.chapter}: {change.new_folder.name} ({new} pages, as {_span('page', splice.start, splice.start + new - 1)})"]
  tail = [number for number, _file in manga.numbered if number > splice.end]
  if tail and splice.delta:
    lines.append(f"{_span('Page', min(tail), max(tail))} become{'s' if len(tail) == 1 else ''} "
                 f"{_span('page', min(tail) + splice.delta, max(tail) + splice.delta)}")
  if splice.repad:
    lines.append(f"Page names get {splice.digits} digits, so every page is renamed")
  if manga.unnumbered:
    lines.append(f"{manga.unnumbered} image(s) with names that are not numbers stay as they are")
  total = len(manga.numbered)
  lines.append(f"{total} pages become {total + splice.delta} pages in total")
  return lines


def replace_plan(request):
  change = _plan(request)
  return {"lines": _lines(change), "recycled": change.new_folder.name}


def replace_run(request):
  change = _plan(request)
  try:
    result = replace_chapter.apply_change(change)
  except replace_chapter.ChangeError as exc:
    raise ActionError(f"{exc} {exc.hint}", 500) from exc
  return {"name": change.manga.folder.name, "warning": " ".join(
      f"{item.name} could not be moved to the recycle bin ({error})." for item, error in result.recycled if error)}


def others(folder):
  """The folders that can hold a new version of a chapter: plain ones first, then merged ones (same order as the terminal)."""
  found = [{"name": f.name, "pages": len(list_images(f)), "merged": chapters_in_name(f) is not None}
           for f in list_subfolders(folder.parent) if f != folder]
  return sorted(found, key=lambda item: item["merged"])
