"""The one engine that changes the pages of a merged manga.

Take pages out (maybe none), put new pages in their place (maybe more, maybe fewer), shift the rest.
Adding, inserting and replacing chapters are all this same step, see edit_merged.py.
"""
import shutil
from collections import namedtuple

from core.chapters.marks import add_mark, save
from core.chapters.number import moved
from core.files import list_images
from core.pages import MIN_DIGITS, page_name
from core.renames import undo_on_failure

STAGING_NAME = ".splice_staging"

# start, end: the pages that are taken out (none when end < start)
# removed:    [(number, file)] the same, as files
# renames:    [(file, new path)] existing pages that get another number or digit count
# placements: [(source file, final name)] the new pages
# marks:      {page number: chapter} after the change
# delta:      how far the pages after the change move
# digits:     how many digits the page numbers have now, repad: True when that is more than before
Splice = namedtuple("Splice", "start end removed renames placements marks delta digits repad")


def plan_splice(manga, start, end, new_pages, chapter_shift):
  """Replace pages start-end by new_pages [(file, chapter number or None)]. Nothing is changed yet.

  chapter_shift: by how many full chapters every marker after the change moves.
  """
  delta = len(new_pages) - (end - start + 1)
  last = max(manga.last_page + delta, start + len(new_pages) - 1)
  digits = max(MIN_DIGITS, manga.digits, len(str(last)))

  removed, renames, marks = [], [], {}
  for number, file in manga.numbered:
    if start <= number <= end:
      removed.append((number, file))
      continue
    chapter = manga.chapter_of(file)
    if number > end:
      number += delta
      if chapter is not None:
        chapter = moved(chapter, chapter_shift)
    target = file.with_name(page_name(number, digits, file.suffix))
    if target != file:
      renames.append((file, target))
    if chapter is not None:
      add_mark(marks, number, chapter)

  placements = [(file, page_name(start + i, digits, file.suffix)) for i, (file, _chapter) in enumerate(new_pages)]
  marks.update({start + i: chapter for i, (_file, chapter) in enumerate(new_pages) if chapter is not None})
  return Splice(start, end, removed, renames, placements, marks, delta, digits, digits > manga.digits)


def apply_splice(folder, splice, expected, meta=None, progress=None):
  """Do the change. If anything fails (Ctrl+C too), the folder is put back as it was.

  Returns the folder that holds the pages that were taken out (not recycled yet), or None when there are none.
  expected: how many images the folder has afterwards. meta: the new content of the meta.json, without the chapters.
  progress(done, total) is called after every copied page.
  """
  staging = folder / STAGING_NAME
  taken_out = folder / f".replaced_pages_{splice.start}-{splice.end}"
  if staging.exists() or taken_out.exists():
    raise FileExistsError(f"Leftover folder from an earlier run: {staging.name} / {taken_out.name}")

  try:
    with undo_on_failure() as renames:
      # 1. Copy the new pages aside under their final names.
      staging.mkdir()
      for done, (file, name) in enumerate(splice.placements, start=1):
        shutil.copy2(file, staging / name)
        if progress:
          progress(done, len(splice.placements))

      # 2. Move the pages that are replaced out of the way.
      if splice.removed:
        taken_out.mkdir()
        for _number, file in splice.removed:
          renames.move(file, taken_out / file.name)

      # 3. Shift the other pages, then put the new ones into the gap.
      renames.move_all(splice.renames)
      for _file, name in splice.placements:
        renames.move(staging / name, folder / name)

      # 4. Check the result and save the meta.json. Before staging goes: an undo needs it.
      found = len(list_images(folder))
      if found != expected:
        raise OSError(f"Expected {expected} images but found {found}.")
      save(folder, splice.marks, renames, meta)
      staging.rmdir()
  except BaseException:
    shutil.rmtree(staging, ignore_errors=True)
    try:
      taken_out.rmdir()          # only works when it is empty, so a page can never be lost here
    except OSError:
      pass
    raise
  return taken_out if splice.removed else None
