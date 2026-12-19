"""Where the chapters of a manga start, saved in its meta.json.

The meta.json comes from another site. What this program adds stands in one block of its own, so the two never mix:

  {"id": 374818, "title": {...}, ...,
   "manga_manager": {"chapters": [{"chapter": 1, "page": 1}, {"chapter": 2, "page": 9}, {"chapter": 2.5, "page": 17}]}}

In the program these are the "marks": {page number: chapter}. "page" is the number in the file name (0009.webp is page 9).
A manga without the block can still have its markers in the file names (009-chapter2.webp), see core/pages.py. The first
change of such a manga moves them into the block.
"""
from core import gallery_meta
from core.chapters.number import FIRST_SUB, PROLOGUE, make_number
from core.renames import undo_on_failure

BLOCK = "manga_manager"
MAX_MARKS = 5000
MAX_NUMBER = 1_000_000


# ---------- reading ----------

def read_marks(folder):
  """{page number: chapter} from the meta.json, or None when it has no block of ours."""
  return _marks_in(gallery_meta.read(folder))


def _marks_in(meta):
  """The file can come from the internet, so every value is checked. What makes no sense is left out."""
  block = (meta or {}).get(BLOCK)
  if not isinstance(block, dict) or not isinstance(block.get("chapters"), list):
    return None
  marks = {}
  for entry in block["chapters"][:MAX_MARKS]:
    if isinstance(entry, dict):
      page, chapter = entry.get("page"), _chapter(entry.get("chapter"))
      if isinstance(page, int) and not isinstance(page, bool) and 1 <= page <= MAX_NUMBER and chapter is not None:
        marks.setdefault(page, chapter)
  return marks


def _chapter(value):
  """2, 2.5 to 2.9, or 0 for the prologue. Else None."""
  if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= MAX_NUMBER:
    return None
  full, tenth = divmod(round(value * 10), 10)
  if abs(value * 10 - round(value * 10)) > 1e-6 or 0 < tenth < FIRST_SUB or (full == PROLOGUE and tenth):
    return None
  return make_number(full, tenth)


def add_mark(marks, page, chapter):
  """Put one more chapter into marks. ValueError when another one starts on that page (003-chapter2.png and 003-chapter3.jpg)."""
  if marks.setdefault(page, chapter) != chapter:
    raise ValueError(f"Chapters {marks[page]} and {chapter} both start at page {page}. Rename or delete one of the two files.")


# ---------- saving ----------

def save(folder, marks, log=None, meta=None):
  """Write the marks into the meta.json. Everything else in that file stays. Raises OSError when it cannot be done.

  log: the Renames of undo_on_failure. When something fails after this, the old meta.json comes back too.
  meta: what the rest of the file becomes (see for_added in core/gallery_meta.py), when that changes too.
  """
  path = folder / gallery_meta.META_NAME
  saved = gallery_meta.read(folder)
  old_marks = _marks_in(saved)
  same_marks = old_marks == marks or (not marks and old_marks is None)
  if same_marks and meta in (None, saved):
    return                                   # nothing new. A manga without chapters does not get a meta.json
  before = path.read_bytes() if path.exists() else None
  if saved is None and before is not None:
    raise OSError("its meta.json is broken or too big. Repair or delete that file first, it is not overwritten")

  new = dict(meta or saved or {})
  if not same_marks:
    block = new.get(BLOCK)
    chapters = [{"chapter": chapter, "page": page} for page, chapter in sorted(marks.items())]
    new[BLOCK] = {**(block if isinstance(block, dict) else {}), "chapters": chapters}
  error = gallery_meta.write(folder, new)
  if error:
    raise OSError(error)
  if log:
    log.on_undo(lambda: path.unlink() if before is None else path.write_bytes(before))


def rename_and_mark(folder, renames, marks):
  """Rename pages [(file, new path)] and save the marks that belong to the new page numbers. Both, or nothing (OSError)."""
  with undo_on_failure() as log:
    log.move_all(renames)
    save(folder, marks, log)


def apply_marks(manga, marks):
  """Give a manga (MangaPages) these marks. The pages keep their numbers; markers in the file names are taken out."""
  rename_and_mark(manga.folder, manga.plain_renames(), marks)
