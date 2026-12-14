"""Start a new chapter on a page (the reader's + Chapter button).

Works on any folder whose pages are numbered, whatever it is called. Page file names change, and the "Chapters 1-N"
at the end of the folder name is changed or added. A wrong marker is fixed with marker.py.
"""
from collections import namedtuple

from core.chapters.merged_folder import chapters_in_name, name_for, renamed_for
from core.pages import MangaPages, parse_page, with_marker
from core.renames import rename_all

# folder: the manga folder, renames: [(file, new path)], lines: what will happen, one sentence each
# inside: True when the page is in the middle of existing chapters, so later chapters get another number
# renamed_folder: the new folder path, or None when the name stays
NewChapter = namedtuple("NewChapter", "folder renames lines inside renamed_folder")


class MarkError(Exception):
  """This page cannot start a chapter. The text can be shown as it is."""


def plan_new_chapter(folder, index):
  """Work out the renames for "a new chapter starts on picture index + 1". Raises MarkError when it cannot be done.

  - no chapter markers yet: the first page becomes Chapter 1 and this page Chapter 2
    (only Chapter 1 when this is the first page itself)
  - this page comes after the start of the last chapter: it becomes the last chapter number + 1
  - this page is in the middle of an earlier chapter: it becomes the next chapter number, and every later chapter
    moves up by one
  - before the first marker: refused

  The folder name follows the number of chapters, see _folder_name.
  """
  manga = MangaPages(folder)
  if not 0 <= index < len(manga.images):
    raise MarkError("That page does not exist.")
  here = manga.images[index]
  parsed = parse_page(here)
  if parsed is None:
    raise MarkError("This page is not numbered like 001.png, so it cannot hold a chapter marker.")
  number, chapter_here = parsed
  _only_once(manga, number)
  if chapter_here:
    raise MarkError(f"Chapter {chapter_here} already starts on this page.")

  renames, lines, inside = _next_to_others(manga, here, number) if manga.markers else _first_markers(manga, here)
  renamed_folder, folder_lines = _folder_name(manga, renames)
  return NewChapter(folder, renames, lines + folder_lines, inside, renamed_folder)


def _folder_name(manga, renames):
  """(new folder path or None, what to say about it).

  The number in the name never goes down, and a folder with a single chapter does not get a "Chapters 1-1".
  """
  folder = manga.folder
  in_name = chapters_in_name(folder) or 0
  chapters = max(in_name, *manga.markers, *(parse_page(target)[1] for _file, target in renames))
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
  """The page number the reader shows for a file."""
  return manga.images.index(file) + 1


def _first_markers(manga, here):
  """(renames, lines, inside) for a manga without any chapter."""
  first_number = min(manga.pages)
  _only_once(manga, first_number)
  first = manga.pages[first_number][0]
  if first == here:
    return [(here, with_marker(here, 1))], [f"Page {_shown(manga, here)} becomes Chapter 1"], False
  return (
      [(first, with_marker(first, 1)), (here, with_marker(here, 2))],
      [f"Page {_shown(manga, first)} becomes Chapter 1", f"Page {_shown(manga, here)} becomes Chapter 2"], False)


def _next_to_others(manga, here, number):
  """(renames, lines, inside) for a manga that has chapters."""
  for chapter, entries in manga.markers.items():
    if len(entries) > 1:
      raise MarkError(f"Chapter {chapter} has more than one marker. Fix it on the Edit page first.")
  starts = {chapter: entries[0] for chapter, entries in manga.markers.items()}       # chapter -> (page number, file)
  before = [chapter for chapter, (start, _file) in starts.items() if start < number]
  if not before:
    first = min(starts, key=lambda chapter: starts[chapter][0])
    raise MarkError(f"Chapter {first} already starts at page {_shown(manga, starts[first][1])}. "
                    "A page before the first chapter cannot be marked here. Use the Edit page.")

  current = max(before, key=lambda chapter: starts[chapter][0])                      # the chapter this page is in
  new_chapter = current + 1
  becomes = f"Page {_shown(manga, here)} becomes Chapter {new_chapter}"
  later = sorted(chapter for chapter in starts if chapter > current)
  if not later:
    return [(here, with_marker(here, new_chapter))], [becomes], False

  first, last = later[0], later[-1]
  shift = (f"Chapter {first} becomes Chapter {first + 1}" if first == last else
           f"Chapters {first}-{last} become Chapters {first + 1}-{last + 1}")
  renames = [(starts[chapter][1], with_marker(starts[chapter][1], chapter + 1)) for chapter in later]
  return (
      [*renames, (here, with_marker(here, new_chapter))],
      [f"Page {_shown(manga, here)} is inside Chapter {current}; the new chapter goes right after it", becomes, shift], True)


def apply_new_chapter(plan):
  """Rename the pages (all or none), then the folder. Returns the error when only the folder could not be renamed."""
  try:
    rename_all(plan.renames)
  except OSError as exc:
    raise MarkError(f"Could not rename the pages ({exc}). Nothing was changed.") from exc
  if plan.renamed_folder is not None:
    try:
      plan.folder.rename(plan.renamed_folder)
    except OSError as exc:
      return exc
  return None
