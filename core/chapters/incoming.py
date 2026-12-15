"""The pages of folders that are about to be put together, with the chapter numbers they get."""
from collections import namedtuple

from core.chapters.number import MAX_SUBS, is_sub, sub_number
from core.files import list_images
from core.pages import parse_page

# pages: [(file, chapter number or None)] in reading order, a number where a chapter starts
# parts: {folder name: Part}, chapters and subs: how many full chapters and sub chapters there are together
Incoming = namedtuple("Incoming", "pages parts chapters subs")
Part = namedtuple("Part", "pages chapters subs")


class NoPages(ValueError):
  """There is nothing to work with."""


def read_incoming(folders, first_chapter=1):
  """Read the folders in this order and number their chapters from first_chapter on.

  The chapters are counted from the markers in the files, never from folder names, so a folder that was already
  merged keeps its chapters and sub chapters. The first page of every folder always starts a full chapter.
  """
  pages, parts = [], {}
  chapter = first_chapter - 1
  for folder in folders:
    before, subs_here, subs = chapter, 0, 0              # subs: behind the current chapter
    images = list_images(folder)
    for i, file in enumerate(images):
      marker = (parse_page(file) or (None, None))[1]
      if i and marker and is_sub(marker) and subs < MAX_SUBS:
        subs, subs_here = subs + 1, subs_here + 1
        pages.append((file, sub_number(chapter, subs)))
      elif i == 0 or marker:
        chapter, subs = chapter + 1, 0
        pages.append((file, chapter))
      else:
        pages.append((file, None))
    parts[folder.name] = Part(len(images), chapter - before, subs_here)
  if not pages:
    raise NoPages("No image files found in the selected folders.")
  return Incoming(pages, parts, chapter - first_chapter + 1, sum(part.subs for part in parts.values()))
