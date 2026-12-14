"""Start a new chapter on a page (the reader's + Chapter button).

Works on any folder whose pages are numbered, whatever it is called. Only page file names change, never the folder
name. A wrong marker is fixed with marker.py.
"""
from collections import namedtuple

from core.pages import MangaPages, parse_page, with_marker
from core.renames import rename_all

# renames: [(file, new path)], lines: what will happen, one sentence each
# inside: True when the page is in the middle of existing chapters, so later chapters get another number
NewChapter = namedtuple("NewChapter", "renames lines inside")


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

  if not manga.markers:
    return _first_markers(manga, here)
  return _next_to_others(manga, here, number)


def _only_once(manga, number):
  if len(manga.pages[number]) > 1:
    raise MarkError(f"Page {number} exists more than once (different extensions). Fix it in the terminal first.")


def _shown(manga, file):
  """The page number the reader shows for a file."""
  return manga.images.index(file) + 1


def _first_markers(manga, here):
  first_number = min(manga.pages)
  _only_once(manga, first_number)
  first = manga.pages[first_number][0]
  if first == here:
    return NewChapter([(here, with_marker(here, 1))], [f"Page {_shown(manga, here)} becomes Chapter 1"], False)
  return NewChapter(
      [(first, with_marker(first, 1)), (here, with_marker(here, 2))],
      [f"Page {_shown(manga, first)} becomes Chapter 1", f"Page {_shown(manga, here)} becomes Chapter 2"], False)


def _next_to_others(manga, here, number):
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
    return NewChapter([(here, with_marker(here, new_chapter))], [becomes], False)

  first, last = later[0], later[-1]
  shift = (f"Chapter {first} becomes Chapter {first + 1}" if first == last else
           f"Chapters {first}-{last} become Chapters {first + 1}-{last + 1}")
  renames = [(starts[chapter][1], with_marker(starts[chapter][1], chapter + 1)) for chapter in later]
  return NewChapter(
      [*renames, (here, with_marker(here, new_chapter))],
      [f"Page {_shown(manga, here)} is inside Chapter {current}; the new chapter goes right after it", becomes, shift], True)


def apply_new_chapter(plan):
  try:
    rename_all(plan.renames)
  except OSError as exc:
    raise MarkError(f"Could not rename the pages ({exc}). Nothing was changed.") from exc
