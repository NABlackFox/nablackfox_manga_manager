"""Delete pages from a manga, number the rest from 1 again, and keep the chapter markers right."""
from core.chapters.marks import save
from core.chapters.number import is_sub, sub_number
from core.files import recycle
from core.pages import MIN_DIGITS, MangaPages, page_name
from core.renames import undo_on_failure

STAGING_NAME = ".delete_pages_staging"     # holds the deleted pages until they are in the recycle bin


def delete_and_renumber(folder, selected):
  """Delete the pages with these numbers. If anything fails, everything is put back as it was.

  Returns (deleted files, pages left, error or None). With an error the deleted pages could not be recycled and are
  still in the hidden folder STAGING_NAME.
  """
  manga, selected = MangaPages(folder), set(selected)
  _check(manga, selected)
  staging = folder / STAGING_NAME
  if staging.exists():
    raise FileExistsError(f"{staging.name} already exists. Check it before running this again.")

  deleted, kept = _split(manga, selected)
  digits = max(MIN_DIGITS, len(str(manga.last_page)))
  renames = [(file, file.with_name(page_name(number, digits, file.suffix))) for number, (file, _chapter) in enumerate(kept, start=1)]
  marks = {number: chapter for number, (_file, chapter) in enumerate(kept, start=1) if chapter is not None}
  try:
    with undo_on_failure() as log:
      staging.mkdir()
      for file in deleted:
        log.move(file, staging / file.name)
      log.move_all(renames)
      save(folder, marks, log)
  except BaseException:
    try:
      staging.rmdir()          # only works when it is empty: a page that could not be put back is never lost
    except OSError:
      pass
    raise
  return len(deleted), len(kept), recycle(staging)


def emptied_chapters(manga, selected):
  """The chapters that would lose every page. Their marker disappears too."""
  left, chapter = {}, None
  for number in sorted(manga.pages):
    marker = manga.chapter_of(manga.pages[number][0])
    chapter = chapter if marker is None else marker
    if chapter is not None:
      left[chapter] = left.get(chapter, 0) + (number not in selected)
  return [chapter for chapter, pages in left.items() if not pages]


def _check(manga, selected):
  if not manga.numbered:
    raise ValueError("No numbered page images were found in this folder.")
  if manga.doubles:
    raise ValueError("Page number(s) appear more than once with different extensions: "
                     f"{', '.join(map(str, manga.doubles))}. Fix these duplicates before deleting pages.")
  if missing := sorted(selected - set(manga.pages)):
    raise ValueError(f"Selected page(s) no longer exist: {', '.join(map(str, missing))}")
  if not selected:
    raise ValueError("Select at least one page.")


def _split(manga, selected):
  """(deleted files, [(kept file, chapter number or None)]).

  The marker of a chapter goes to its first page that is kept. When a whole chapter is deleted, its marker is too.
  Full chapters then keep their numbers; sub chapters are counted from .5 again.
  """
  deleted, kept = [], []
  chapter, marked = None, set()
  subs = {}                    # {full chapter: how many of its sub chapters are kept}
  for number in sorted(manga.pages):
    file = manga.pages[number][0]
    marker = manga.chapter_of(file)
    if marker is not None:
      chapter = marker
    if number in selected:
      deleted.append(file)
    elif chapter is None or chapter in marked:
      kept.append((file, None))
    else:
      marked.add(chapter)
      new_number = chapter
      if is_sub(chapter):
        subs[int(chapter)] = subs.get(int(chapter), 0) + 1
        new_number = sub_number(int(chapter), subs[int(chapter)])
      kept.append((file, new_number))
  return deleted, kept
