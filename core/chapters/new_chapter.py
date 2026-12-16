"""Start a new chapter or sub chapter on a page (the Edit page's "Start chapter here").

Works on any folder whose pages are numbered, whatever it is called. The "Chapters 1-N" at the end of the folder name is
changed or added. A wrong marker is fixed with marker.py or kind.py.
"""
from collections import namedtuple

from core.chapters.merged_folder import chapters_in_name, name_for, renamed_for
from core.chapters.number import is_sub, moved
from core.chapters.renumber import apply_plan, chapters_in_order, marks_for, number_again
from core.pages import MangaPages, parse_page

# manga: MangaPages, chapter: the number of the new chapter
# marks: {page number: chapter} afterwards, lines: what will happen, one sentence each
# inside: True when the page is in the middle of existing chapters, so later chapters get another number
# renamed_folder: the new folder path, or None when the name stays
NewChapter = namedtuple("NewChapter", "manga chapter marks lines inside renamed_folder")


class MarkError(Exception):
  """This page cannot start a chapter. The text can be shown as it is."""


def plan_new_chapter(folder, index, sub=False):
  """Work out what happens for "a new chapter starts on picture index + 1". Raises MarkError when it cannot be done.

  - no chapter markers yet: the first page becomes Chapter 1 and this page Chapter 2
    (only Chapter 1 when this is the first page itself)
  - this page comes after the start of the last chapter: it becomes the last chapter number + 1
  - this page is in the middle of an earlier chapter: it becomes the next chapter number, and every later chapter
    moves up by one
  - before the first marker: refused
  With sub it becomes a sub chapter of the chapter this page is in (2.5, or 2.6 behind 2.5), and later sub chapters of
  that chapter move up.

  The folder name follows the number of chapters, see _folder_name.
  """
  manga = MangaPages(folder)
  if not 0 <= index < len(manga.images):
    raise MarkError("That page does not exist.")
  here = manga.images[index]
  if parse_page(here) is None:
    raise MarkError("This page is not numbered like 0001.png, so it cannot hold a chapter marker.")
  number, chapter_here = parse_page(here)[0], manga.chapter_of(here)
  _only_once(manga, number)
  if chapter_here:
    raise MarkError(f"Chapter {chapter_here} already starts on this page.")

  try:
    numbered, lines, inside = (_next_to_others if manga.markers else _first_markers)(manga, here, number, sub)
    marks = marks_for(numbered)
  except ValueError as exc:            # too many sub chapters, or two chapters on one page
    raise MarkError(str(exc)) from exc
  renamed_folder, folder_lines = _folder_name(manga, numbered)
  chapter = next(new for file, _old, new in numbered if file == here)
  return NewChapter(manga, chapter, marks, lines + folder_lines, inside, renamed_folder)


def _folder_name(manga, numbered):
  """(new folder path or None, what to say about it).

  The number in the name never goes down, and a folder with a single full chapter does not get a "Chapters 1-1".
  """
  folder = manga.folder
  in_name = chapters_in_name(folder) or 0
  chapters = max(in_name, *(int(new) for _file, _old, new in numbered))
  if chapters == in_name or chapters < 2:
    return None, []
  new_folder = renamed_for(folder, chapters)
  if new_folder is None:
    return None, [f'The folder keeps its name, because "{name_for(folder.name, chapters)}" already exists']
  return new_folder, [f'The folder becomes "{new_folder.name}"']


def _only_once(manga, number):
  if len(manga.pages[number]) > 1:
    raise MarkError(f"Page {number} exists more than once (different extensions). Fix it in the terminal first.")


def _shown(manga, file):
  """The page number the browser shows for a file."""
  return manga.images.index(file) + 1


def _first_markers(manga, here, _number, sub):
  """(result of number_again, lines, inside) for a manga without any chapter."""
  first_number = min(manga.pages)
  _only_once(manga, first_number)
  first = manga.pages[first_number][0]
  if first == here:
    if sub:
      raise MarkError("This is the first page. A sub chapter needs a full chapter before it.")
    numbered = number_again([(here, None, False)])
  else:
    numbered = number_again([(first, None, False), (here, None, sub)])
  return numbered, [f"Page {_shown(manga, file)} becomes Chapter {new}" for file, _old, new in numbered], False


def _next_to_others(manga, here, number, sub):
  """(result of number_again, lines, inside) for a manga that has chapters."""
  try:
    order = chapters_in_order(manga)
  except ValueError as exc:
    raise MarkError(f"{exc} Fix it on the Edit page first.") from exc
  before = [entry for entry in order if entry[1] < number]
  if not before:
    first, _page, file = order[0]
    raise MarkError(f"Chapter {first} already starts at page {_shown(manga, file)}. "
                    "A page before the first chapter cannot be marked here. Use the Edit page.")

  entries = [(file, chapter, is_sub(chapter)) for chapter, _page, file in order]
  entries.insert(len(before), (here, None, sub))
  numbered = number_again(entries)
  new_chapter = numbered[len(before)][2]
  lines = [f"Page {_shown(manga, here)} becomes Chapter {new_chapter}"]
  later = [chapter for chapter, _page, _file in order[len(before):] if not is_sub(chapter)]
  inside = len(before) < len(order)
  if inside and not sub:
    lines.insert(0, f"Page {_shown(manga, here)} is inside Chapter {before[-1][0]}; the new chapter goes right after it")
  return numbered, lines + _moved_lines(numbered, [] if sub else later), inside


def _moved_lines(numbered, later):
  """What happens to the chapters behind the new one. later: the full chapters that move up."""
  lines = []
  if later:
    first, last = later[0], later[-1]
    lines.append(f"Chapter {first} becomes Chapter {first + 1}" if first == last else
                 f"Chapters {first}-{last} become Chapters {first + 1}-{last + 1}")
  # A sub chapter moves together with its full chapter. Only the others are named.
  for _file, old, new in numbered:
    if old is not None and is_sub(old) and new != moved(old, int(old) in later):
      lines.append(f"Chapter {old} becomes Chapter {new}")
  return lines


def apply_new_chapter(plan):
  """Save the chapters, then rename the folder. Returns the error when only the folder could not be renamed."""
  try:
    return apply_plan(plan)
  except OSError as exc:
    raise MarkError(f"Could not save the chapters ({exc}). Nothing was changed.") from exc
