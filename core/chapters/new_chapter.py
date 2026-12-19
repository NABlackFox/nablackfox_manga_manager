"""Start a new chapter or sub chapter on a page (the Edit page's "Start chapter here").

Works on any folder whose pages are numbered, whatever it is called. The "Chapters 1-N" at the end of the folder name is
changed or added. A wrong marker is fixed with marker.py or kind.py.
"""
from collections import namedtuple

from core.chapters.merged_folder import chapters_in_name, name_for, renamed_for
from core.chapters.number import PROLOGUE, is_sub, moved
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
  - this page comes after the start of the last chapter: it becomes the last chapter number + 1
  - this page is in the middle of an earlier chapter: it becomes the next chapter number, and every later chapter
    moves up by one
  - before the first marker: refused
  - the first page of the manga: it becomes the prologue, see _first_page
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
  on_first_page = number == min(manga.pages) and not sub
  if chapter_here is not None and not (on_first_page and chapter_here in (PROLOGUE, 1)):
    raise MarkError(f"Chapter {chapter_here} already starts on this page.")

  by = 0                               # how far the full chapters move because of the prologue
  try:
    if on_first_page:
      numbered, lines, by = _first_page(manga, here, chapter_here)
      inside = False
    else:
      numbered, lines, inside = (_next_to_others if manga.markers else _first_markers)(manga, here, number, sub)
    marks = marks_for(numbered)
  except ValueError as exc:            # too many sub chapters, or two chapters on one page
    raise MarkError(str(exc)) from exc
  renamed_folder, folder_lines = _folder_name(manga, numbered, by)
  chapter = next(new for file, _old, new in numbered if file == here)
  return NewChapter(manga, chapter, marks, lines + folder_lines, inside, renamed_folder)


def _folder_name(manga, numbered, by):
  """(new folder path or None, what to say about it).

  The number in the name only goes down when chapter 1 becomes the prologue (by = -1). A folder with a single full chapter
  does not get a "Chapters 1-1".
  """
  folder = manga.folder
  in_name = chapters_in_name(folder) or 0
  chapters = max(in_name + by if in_name > 1 else in_name, *(int(new) for _file, _old, new in numbered))
  if chapters == in_name or chapters < (1 if in_name else 2):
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
  if first == here:                    # only with sub, see _first_page
    raise MarkError("This is the first page. A sub chapter needs a full chapter before it.")
  numbered = number_again([(first, None, False), (here, None, sub)])
  return numbered, [f"Page {_shown(manga, file)} becomes Chapter {new}" for file, _old, new in numbered], False


def _in_order(manga):
  try:
    return chapters_in_order(manga)
  except ValueError as exc:
    raise MarkError(f"{exc} Fix it on the Edit page first.") from exc


def _before_first(manga, order):
  first, _page, file = order[0]
  return MarkError(f"Chapter {first} already starts at page {_shown(manga, file)}. "
                   "A page before the first chapter cannot be marked here. Use the Edit page.")


def _first_page(manga, here, chapter_here):
  """Somebody chose the first page by hand: it is the prologue, chapter 0. Choosing it again makes it chapter 1 again.

  Returns ([(file, old number, new number)], lines, by). by: how far the chapters move, -1 when chapter 1 becomes the
  prologue, 1 for the way back, 0 when the first page had no chapter.
  """
  order, page = _in_order(manga), _shown(manga, here)
  prologue = f"Page {page} becomes Chapter {PROLOGUE}, the prologue"
  if chapter_here is None:
    if order and order[0][0] != 1:
      raise _before_first(manga, order)
    return [(here, None, PROLOGUE), *((file, chapter, chapter) for chapter, _page, file in order)], [prologue], 0

  by = 1 if chapter_here == PROLOGUE else -1
  own = [chapter for chapter, _page, _file in order if is_sub(chapter) and int(chapter) == 1]
  if by < 0 and own:
    raise MarkError(f"Chapter 1 has sub chapters of its own ({', '.join(map(str, own))}), and a prologue has none. "
                    "Make them full chapters first.")
  numbered = [(file, chapter, moved(chapter, by)) for chapter, _page, file in order]
  later = [chapter for chapter, _page, _file in order[1:] if not is_sub(chapter)]
  first_line = prologue if by < 0 else f"Page {page} becomes Chapter 1, no longer the prologue"
  return numbered, [first_line, *_moved_lines(numbered, later, by)], by


def _next_to_others(manga, here, number, sub):
  """(result of number_again, lines, inside) for a manga that has chapters."""
  order = _in_order(manga)
  before = [entry for entry in order if entry[1] < number]
  if not before:
    raise _before_first(manga, order)
  if sub and before[-1][0] == PROLOGUE:
    raise MarkError("This page is in the prologue, and a prologue has no sub chapters.")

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


def _moved_lines(numbered, later, by=1):
  """What happens to the chapters behind the new one. later: the full chapters that move, by: how far."""
  lines = []
  if later:
    first, last = later[0], later[-1]
    lines.append(f"Chapter {first} becomes Chapter {first + by}" if first == last else
                 f"Chapters {first}-{last} become Chapters {first + by}-{last + by}")
  # A sub chapter moves together with its full chapter. Only the others are named.
  for _file, old, new in numbered:
    if old is not None and is_sub(old) and new != moved(old, by if int(old) in later else 0):
      lines.append(f"Chapter {old} becomes Chapter {new}")
  return lines


def apply_new_chapter(plan):
  """Save the chapters, then rename the folder. Returns the error when only the folder could not be renamed."""
  try:
    return apply_plan(plan)
  except OSError as exc:
    raise MarkError(f"Could not save the chapters ({exc}). Nothing was changed.") from exc
