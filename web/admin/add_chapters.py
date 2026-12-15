"""Edit page: add, insert or replace chapters of a merged manga (the terminal's Edit Merged Chapters menu)."""
from core.chapters import edit_merged
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import chapters_in_name
from core.files import list_images, list_subfolders
from core.pages import MangaPages
from web.shared.requests import ActionError, unchanged_manga


def _plan(request):
  """Check what the page sent and turn it into a Change (see core/chapters/edit_merged.py)."""
  folder = unchanged_manga(request)
  action, names = request.data.get("action"), request.data.get("names")
  if chapters_in_name(folder) is None:
    raise ActionError("Only a merged manga (its name ends in Chapters 1-N) can get more chapters.")
  if not isinstance(names, list) or not names or any(not isinstance(name, str) for name in names):
    raise ActionError("Select at least one folder with new pages.")
  if len(set(names)) != len(names):
    raise ActionError("A folder can only be selected once.")
  available = {f.name: f for f in list_subfolders(folder.parent) if f != folder}
  if missing := [name for name in names if name not in available]:
    raise ActionError(f"This folder no longer exists: {missing[0]}", 409)

  chosen, manga = [available[name] for name in names], MangaPages(folder)
  if action in ("insert", "replace") and not manga.numbered:
    raise ActionError("There are no numbered pages in this manga.")
  chapter = str(request.data.get("chapter"))
  try:
    if action == "add":
      return edit_merged.plan_add(manga, chosen)
    if action == "insert":
      return edit_merged.plan_insert(manga, chosen, edit_merged.parse_insert(manga, chapter))
    if action == "replace":
      if len(chosen) != 1:
        raise ActionError("Choose exactly one folder with the new version of the chapter.")
      return edit_merged.plan_replace(manga, chosen[0], edit_merged.parse_replace(manga, chapter))
  except NoPages as exc:
    raise ActionError(str(exc)) from exc
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc
  raise ActionError("Choose what to do.")


def _span(word, first, last):
  return f"{word} {first}" if first == last else f"{word}s {first}-{last}"


def _with_subs(subs):
  return f" with {subs} sub chapter{'' if subs == 1 else 's'}" if subs else ""


def _lines(change, action):
  """What will happen, one sentence per line (the same facts the terminal shows before its question)."""
  splice, manga, lines = change.splice, change.manga, []
  page, chapter = splice.start, change.first_chapter
  if action == "replace":
    lines.append(f"Chapter {chapter}: {_span('page', splice.start, splice.end)} ({len(splice.removed)} pages) are taken out")
  for folder in change.new_folders:
    part = change.incoming.parts[folder.name]
    if not part.pages:
      lines.append(f"{folder.name}: no images, adds no chapter")
      continue
    lines.append(f"{_span('Chapter', chapter, chapter + part.chapters - 1)}: {folder.name} "
                 f"({part.pages} pages{_with_subs(part.subs)}, as {_span('page', page, page + part.pages - 1)})")
    page, chapter = page + part.pages, chapter + part.chapters
  first, last = change.first_chapter, change.count
  if action == "insert" and first <= last:
    lines.append(f"{_span('Chapter', first, last)} become{'s' if first == last else ''} "
                 f"{_span('chapter', first + change.added, last + change.added)}")
  tail = [number for number, _file in manga.numbered if number > splice.end]
  if tail and splice.delta:
    lines.append(f"{_span('Page', min(tail), max(tail))} become{'s' if len(tail) == 1 else ''} "
                 f"{_span('page', min(tail) + splice.delta, max(tail) + splice.delta)}")
  if splice.repad:
    lines.append(f"The page count now needs {splice.digits} digits, so every page is renamed to {splice.digits} digits")
  if manga.unnumbered:
    lines.append(f"{manga.unnumbered} image(s) with names that are not numbers stay as they are")
  total = len(manga.numbered)
  lines.append(f"{total} pages become {total + splice.delta} pages in total")
  if change.subs:
    chapters = change.count + change.added
    lines.append(f"{chapters} chapter{'' if chapters == 1 else 's'} and {change.subs} sub chapter{'' if change.subs == 1 else 's'} in total")
  return lines


def chapters_plan(request):
  change = _plan(request)
  action = request.data["action"]
  return {"lines": _lines(change, action), "name": change.renamed_folder.name if change.renamed_folder else None,
          "keeps_name": action == "replace", "recycled": [f.name for f in change.new_folders]}


def chapters_run(request):
  change = _plan(request)
  try:
    result = edit_merged.apply_change(change)
  except edit_merged.ChangeError as exc:
    raise ActionError(f"{exc} {exc.hint}", 500) from exc
  warnings = [f"{item.name} could not be moved to the recycle bin ({error})." for item, error in result.recycled if error]
  if result.rename_error:
    warnings.append(f"The manga folder could not be renamed ({result.rename_error}).")
  renamed = change.renamed_folder is not None and result.rename_error is None
  return {"name": (change.renamed_folder if renamed else change.manga.folder).name, "warning": " ".join(warnings)}


def others(folder):
  """The folders that can be put into this manga: plain ones first, then merged ones (same order as the terminal)."""
  found = [{"name": f.name, "pages": len(list_images(f)), "merged": chapters_in_name(f) is not None}
           for f in list_subfolders(folder.parent) if f != folder]
  return sorted(found, key=lambda item: item["merged"])
