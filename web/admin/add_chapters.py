"""Edit page: add, insert or replace chapters of a merged manga (the terminal's Edit Merged Chapters menu)."""
from collections import namedtuple

from terminal.author_menu.edit_merged_menu.add_missing_chapter import add_missing_chapter
from terminal.author_menu.edit_merged_menu.add_new_chapters import add_new_chapters
from terminal.author_menu.edit_merged_menu.update_chapter import update_chapter
from terminal.author_menu.shared import merge_manga, merged_folder
from terminal.author_menu.shared.splice_service import ChangeError, apply_change
from terminal.shared.utils import list_images, list_subfolders
from web.admin.edit import unchanged
from web.admin.jobs import ActionError

# first: number of the first new chapter, added: how many chapters the new folders hold, count: chapters before
Change = namedtuple("Change", "folder info plan chosen renamed first added count pages chapters")


def _plan(request):
  folder = unchanged(request)
  action, names = request.data.get("action"), request.data.get("names")
  if merged_folder.merged_chapter_count(folder) is None:
    raise ActionError("Only a merged manga (its name ends in Chapters 1-N) can get more chapters.")
  if not isinstance(names, list) or not names or any(not isinstance(name, str) for name in names):
    raise ActionError("Select at least one folder with new pages.")
  if len(set(names)) != len(names):
    raise ActionError("A folder can only be selected once.")
  others = {f.name: f for f in list_subfolders(folder.parent) if f != folder}
  if missing := [name for name in names if name not in others]:
    raise ActionError(f"This folder no longer exists: {missing[0]}", 409)
  chosen = [others[name] for name in names]
  file_plan = merge_manga.build_plan(chosen)
  if not file_plan:
    raise ActionError("No image files found in the selected folders.")

  info = merged_folder.scan_merged_folder(folder)
  pages, markers = merged_folder.read_pages(folder)
  count = merged_folder.chapter_count(folder, markers)
  added, chapters = merge_manga.count_chapters(file_plan)
  if not info.existing and action != "add":
    raise ActionError("There are no numbered pages in this manga.")
  position = str(request.data.get("chapter"))
  try:
    if action == "add":
      plan, first = add_new_chapters.build_add_new_plan(info, count, file_plan)
    elif action == "insert":
      first, start = add_missing_chapter.parse_position(position, count, pages, markers)
      plan = add_missing_chapter.build_add_missing_plan(info, first, start, file_plan)
    elif action == "replace":
      if len(chosen) != 1:
        raise ActionError("Choose exactly one folder with the new version of the chapter.")
      first, (start, end) = update_chapter.parse_chapter(position, count, pages, markers)
      plan = update_chapter.build_update_plan(info, first, start, end, list_images(chosen[0]))
      added, chapters = 0, {}
    else:
      raise ActionError("Choose what to do.")
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc
  renamed = None if action == "replace" else merged_folder.build_updated_folder(folder, count + added)
  counts = {}
  for _file, label in file_plan:
    counts[label] = counts.get(label, 0) + 1
  return Change(folder, info, plan, chosen, renamed, first, added, count, counts, chapters)


def _span(word, first, last):
  return f"{word} {first}" if first == last else f"{word}s {first}-{last}"


def _lines(change, action):
  """What will happen, one sentence per line (the same facts the terminal shows before its question)."""
  plan, lines = change.plan, []
  page, chapter = plan.start, change.first
  if action == "replace":
    lines.append(f"Chapter {change.first}: {_span('page', plan.start, plan.end)} ({len(plan.removed)} pages) are taken out")
  for folder in change.chosen:
    amount = change.pages.get(folder.name, 0)
    if not amount:
      lines.append(f"{folder.name}: no images, adds no chapter")
      continue
    holds = change.chapters.get(folder.name, 1)
    lines.append(f"{_span('Chapter', chapter, chapter + holds - 1)}: {folder.name} ({amount} pages, as {_span('page', page, page + amount - 1)})")
    page, chapter = page + amount, chapter + holds
  if action == "insert" and change.first <= change.count:
    lines.append(f"{_span('Chapter', change.first, change.count)} become{'s' if change.first == change.count else ''} "
                 f"{_span('chapter', change.first + change.added, change.count + change.added)}")
  tail = [number for number, _file in change.info.existing if number > plan.end]
  if tail and plan.delta:
    lines.append(f"{_span('Page', min(tail), max(tail))} become{'s' if len(tail) == 1 else ''} "
                 f"{_span('page', min(tail) + plan.delta, max(tail) + plan.delta)}")
  if plan.repad:
    lines.append(f"The page count now needs {plan.width} digits, so every page is renamed to {plan.width} digits")
  if change.info.ignored:
    lines.append(f"{change.info.ignored} image(s) with names that are not numbers stay as they are")
  total = len(change.info.existing)
  lines.append(f"{total} pages become {total + plan.delta} pages in total")
  return lines


def chapters_plan(request):
  change = _plan(request)
  action = request.data["action"]
  return {"lines": _lines(change, action), "name": change.renamed.name if change.renamed else None,
          "keeps_name": action == "replace", "recycled": [f.name for f in change.chosen]}


def chapters_run(request):
  change = _plan(request)
  try:
    result = apply_change(change.folder, change.plan, change.info, change.chosen, change.renamed)
  except ChangeError as exc:
    raise ActionError(f"{exc} {exc.hint}", 500) from exc
  warnings = [f"{item.name} could not be moved to the recycle bin ({error})." for item, error in result.recycled if error]
  if result.rename_error:
    warnings.append(f"The manga folder could not be renamed ({result.rename_error}).")
  renamed = change.renamed is not None and result.rename_error is None
  return {"name": (change.renamed if renamed else change.folder).name, "warning": " ".join(warnings)}


def others(folder):
  """The folders that can be put into this manga: plain ones first, then merged ones (same order as the terminal)."""
  found = [{"name": f.name, "pages": len(list_images(f)), "merged": merged_folder.merged_chapter_count(f) is not None}
           for f in list_subfolders(folder.parent) if f != folder]
  return sorted(found, key=lambda item: item["merged"])
