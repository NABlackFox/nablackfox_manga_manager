"""Add, insert or replace chapters in a merged manga.

First plan_add, plan_insert or plan_replace: they look at everything and change nothing. Show the Change to the
user, then give it to apply_change.
"""
from collections import namedtuple

from core import gallery_meta
from core.chapters.incoming import Incoming, NoPages, Part, read_incoming
from core.chapters.merged_folder import all_chapters, chapter_count, renamed_for, sub_chapters
from core.chapters.number import parse_chapter
from core.chapters.ranges import chapter_pages, chapter_start
from core.chapters.splice import apply_splice, plan_splice
from core.files import list_images, recycle

# manga:          MangaPages of the merged manga as it is now
# splice:         what happens to the pages (splice.py)
# new_folders:    the folders that are put in, incoming: their pages and chapters (incoming.py)
# first_chapter:  the number of the first new (or replaced) chapter
# count, added:   full chapters before the change, and how many are added
# subs:           sub chapters after the change
# renamed_folder: the new folder path, or None when the name stays
Change = namedtuple("Change", "manga splice new_folders incoming first_chapter count added subs renamed_folder")

# id_count: gallery ids now in meta.json, recycled: [(folder, error or None)], rename_error: None when it worked
ChangeResult = namedtuple("ChangeResult", "id_count recycled rename_error")


class ChangeError(Exception):
  """The change was not finished. step: "splice" (undone), "count" or "meta"; hint: what that means for the files."""

  def __init__(self, step, message, hint):
    super().__init__(message)
    self.step, self.hint = step, hint


# ---------- checking a chapter number that was typed ----------

def parse_insert(manga, text):
  """The chapter number where new chapters go. One more than the last chapter means: at the end."""
  count = chapter_count(manga)
  chapter = parse_chapter(text, range(1, count + 2))
  _insert_page(manga, chapter, count)            # raises when that chapter has no usable marker
  return chapter


def parse_replace(manga, text):
  """The number of the chapter that is replaced. Can be a sub chapter."""
  chapter = parse_chapter(text, all_chapters(manga))
  chapter_pages(manga, chapter, chapter_count(manga))        # raises when its start or end is not clear
  return chapter


def _insert_page(manga, chapter, count):
  return manga.last_page + 1 if chapter > count else chapter_start(manga, chapter)


# ---------- planning ----------

def plan_add(manga, new_folders):
  """Put the folders after the last page."""
  first_chapter = chapter_count(manga) + 1
  incoming = read_incoming(new_folders, first_chapter)
  return _plan_new_chapters(manga, new_folders, incoming, first_chapter, manga.last_page + 1)


def plan_insert(manga, new_folders, chapter):
  """Put the folders in as chapter `chapter`. The chapters from there on move up."""
  incoming = read_incoming(new_folders, chapter)
  _needs_pages(manga)
  return _plan_new_chapters(manga, new_folders, incoming, chapter, _insert_page(manga, chapter, chapter_count(manga)))


def _plan_new_chapters(manga, new_folders, incoming, first_chapter, page):
  count, added = chapter_count(manga), incoming.chapters
  splice = plan_splice(manga, page, page - 1, incoming.pages, added)        # takes no page out
  return Change(manga, splice, new_folders, incoming, first_chapter, count, added, len(sub_chapters(manga)) + incoming.subs,
                renamed_for(manga.folder, count + added))


def plan_replace(manga, new_folder, chapter):
  """Take the pages of one chapter out and put the pages of new_folder in. The chapter numbers stay."""
  files = list_images(new_folder)
  if not files:
    raise NoPages("No image files found in the selected folders.")
  _needs_pages(manga)
  count = chapter_count(manga)
  start, end = chapter_pages(manga, chapter, count)
  # The new version is one chapter, whatever markers its files carry.
  pages = [(file, chapter if i == 0 else None) for i, file in enumerate(files)]
  incoming = Incoming(pages, {new_folder.name: Part(len(pages), 1, 0)}, 1, 0)
  return Change(manga, plan_splice(manga, start, end, pages, 0), [new_folder], incoming, chapter, count, 0,
                len(sub_chapters(manga)), None)


def _needs_pages(manga):
  if not manga.numbered:
    raise NoPages("There are no numbered pages in this manga.")


# ---------- doing it ----------

def apply_change(change, progress=None):
  """Change the pages, check the result, save the gallery ids, then recycle what is left over and rename the folder."""
  folder, splice = change.manga.folder, change.splice
  try:
    taken_out = apply_splice(folder, splice, progress=progress)
  except Exception as exc:
    raise ChangeError("splice", str(exc), "Everything was rolled back. Nothing was changed.") from exc

  expected = len(change.manga.images) - len(splice.removed) + len(splice.placements)
  found = len(list_images(folder))
  if found != expected:
    raise ChangeError("count", f"expected {expected} images but found {found}.",
                      "Nothing was recycled or renamed. Please check the folder.")

  # The new folders (and their meta.json) are about to go to the recycle bin: keep their ids first.
  meta_error, id_count = gallery_meta.write_for_added(folder, change.new_folders)
  if meta_error:
    raise ChangeError("meta", f"Could not update meta.json: {meta_error}",
                      "Nothing was recycled or renamed. Please check the folder.")

  left_over = ([taken_out] if taken_out else []) + list(change.new_folders)
  recycled = [(item, recycle(item)) for item in left_over]

  rename_error = None
  if change.renamed_folder is not None:
    try:
      folder.rename(change.renamed_folder)
    except Exception as exc:
      rename_error = exc
  return ChangeResult(id_count, recycled, rename_error)
