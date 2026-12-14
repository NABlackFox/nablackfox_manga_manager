"""Start a new chapter from the reader.

This reuses the terminal's marker code on purpose (same file naming, same rename-with-undo), so the web
and the terminal always agree. It only does one thing: start a new chapter on the page you are reading.
A wrong marker is fixed on the edit page or in the terminal. Only page file names change, never the folder name.
Works on any folder, whatever it is called.

When the page sits in the middle of a chapter, the new chapter is squeezed in after it and every later chapter
moves up by one (the reader asks for a confirmation first, see `Plan.inside`).
"""
from collections import namedtuple

from terminal.shared.utils import list_images, parse_page
from terminal.author_menu.chapter_marker.chapter_marker import apply_renames, with_marker
from terminal.author_menu.shared.merged_folder import read_pages

# inside: None, or (chapter, chapter_after) when the page is in the middle of existing chapters
Plan = namedtuple("Plan", "renames lines inside")


class MarkError(Exception):
  """Something the reader can understand: shown to the user as it is."""


def plan_new_chapter(folder, index):
  """Work out the renames for 'a new chapter starts on page index+1'. Raises MarkError if it should not be done.

  - no chapter markers yet: the first page becomes Chapter 1 and this page Chapter 2
    (only Chapter 1 when you are on the first page itself)
  - markers exist and the page is after the last chapter's start: it becomes the last chapter number + 1
  - markers exist and the page is in the middle of two chapters: it becomes the next chapter number and every
    later chapter moves up by one (plan.inside is set so the reader can ask for a confirmation)
  - before the first marker: refused (use the edit page)
  """
  files = list_images(folder)
  if not 0 <= index < len(files):
    raise MarkError("That page does not exist.")
  pages, markers = read_pages(folder)
  here = files[index]
  parsed = parse_page(here)
  if parsed is None:
    raise MarkError("This page is not numbered like 001.png, so it cannot hold a chapter marker.")
  number, chapter_here = parsed
  if len(pages[number]) > 1:
    raise MarkError(f"Page {number} exists more than once (different extensions). Fix it in the terminal first.")
  if chapter_here:
    raise MarkError(f"Chapter {chapter_here} already starts on this page.")

  position = lambda file: files.index(file) + 1     # the page numbers the reader shows
  renames, lines = [], []
  inside = shift_line = None

  if not markers:
    first_number = min(pages)
    first = pages[first_number][0]
    if len(pages[first_number]) > 1:
      raise MarkError(f"Page {first_number} exists more than once (different extensions). Fix it in the terminal first.")
    if first != here:
      renames.append((first, with_marker(first, 1)))
      lines.append(f"Page {position(first)} becomes Chapter 1")
      new_chapter = 2
    else:
      new_chapter = 1
  else:
    for chapter, entries in markers.items():
      if len(entries) > 1:
        raise MarkError(f"Chapter {chapter} has more than one marker. Fix it on the Edit page first.")
    starts = {chapter: entries[0][0] for chapter, entries in markers.items()}
    if number in starts.values():
      raise MarkError("A chapter already starts on this page.")
    before = [chapter for chapter, start in starts.items() if start < number]
    if not before:
      raise MarkError(
          f"Chapter {min(starts, key=starts.get)} already starts at page "
          f"{position(markers[min(starts, key=starts.get)][0][1])}. "
          "A page before the first chapter cannot be marked here. Use the Edit page.")
    current = max(before, key=lambda chapter: starts[chapter])    # the chapter this page is in
    new_chapter = current + 1
    later = sorted((chapter for chapter in markers if chapter > current), reverse=True)
    if later:
      inside = (current, new_chapter)
      for chapter in later:
        file = markers[chapter][0][1]
        renames.append((file, with_marker(file, chapter + 1)))
      shift_line = (f"Chapter {later[-1]} becomes Chapter {later[-1] + 1}" if len(later) == 1 else
                    f"Chapters {later[-1]}-{later[0]} become Chapters {later[-1] + 1}-{later[0] + 1}")

  renames.append((here, with_marker(here, new_chapter)))
  if inside:
    lines.append(f"Page {position(here)} is inside Chapter {inside[0]}; the new chapter goes right after it")
  lines.append(f"Page {position(here)} becomes Chapter {new_chapter}")
  if shift_line:
    lines.append(shift_line)
  return Plan(renames, lines, inside)


def apply(plan):
  try:
    apply_renames(plan.renames)
  except OSError as exc:
    raise MarkError(f"Could not rename the pages ({exc}). Nothing was changed.") from exc
