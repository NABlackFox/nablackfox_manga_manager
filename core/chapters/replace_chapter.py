"""Replace one chapter of a merged manga by another version of it.

First plan_replace: it looks at everything and changes nothing. Show the Change to the user, then give it to apply_change.
"""
from collections import namedtuple

from core import gallery_meta
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import all_chapters, chapter_count
from core.chapters.number import parse_chapter
from core.chapters.ranges import chapter_pages
from core.chapters.splice import apply_splice, plan_splice
from core.files import list_images, recycle

# manga:      MangaPages of the merged manga as it is now
# splice:     what happens to the pages (splice.py)
# new_folder: the folder with the new version
# chapter:    the number of the chapter, it stays
Change = namedtuple("Change", "manga splice new_folder chapter")

# id_count: gallery ids now in meta.json, recycled: [(folder, error or None)]
ChangeResult = namedtuple("ChangeResult", "id_count recycled")


class ChangeError(Exception):
  """The change could not be done. hint: what that means for the files."""

  hint = "Everything was rolled back. Nothing was changed."


def parse_replace(manga, text):
  """The number of the chapter that is replaced. Can be a sub chapter."""
  chapter = parse_chapter(text, all_chapters(manga))
  chapter_pages(manga, chapter, chapter_count(manga))        # raises when its start or end is not clear
  return chapter


def plan_replace(manga, new_folder, chapter):
  """Take the pages of one chapter out and put the pages of new_folder in. The chapter numbers stay."""
  files = list_images(new_folder)
  if not files:
    raise NoPages("No image files found in the selected folder.")
  if not manga.numbered:
    raise NoPages("There are no numbered pages in this manga.")
  start, end = chapter_pages(manga, chapter, chapter_count(manga))
  return Change(manga, plan_splice(manga, start, end, files, chapter), new_folder, chapter)


def apply_change(change, progress=None):
  """Change the pages and the meta.json (completely, or not at all), then recycle what is left over."""
  folder, splice = change.manga.folder, change.splice
  expected = len(change.manga.images) - len(splice.removed) + len(splice.placements)
  try:
    # The new folder (and its meta.json) goes to the recycle bin afterwards, so its ids are kept here.
    meta = gallery_meta.for_added(folder, [change.new_folder])
    taken_out = apply_splice(folder, splice, expected, meta, progress)
  except Exception as exc:
    raise ChangeError(str(exc)) from exc
  return ChangeResult(len((meta or {}).get("ids", [])), [(item, recycle(item)) for item in (taken_out, change.new_folder)])
