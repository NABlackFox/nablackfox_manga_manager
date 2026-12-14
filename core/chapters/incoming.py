"""The pages of folders that are about to be put together, with the chapter numbers they get."""
from collections import namedtuple

from core.files import list_images
from core.pages import parse_page

# pages: [(file, chapter number or None)] in reading order, a number where a chapter starts
# parts: {folder name: Part}, chapters: how many chapters there are together
Incoming = namedtuple("Incoming", "pages parts chapters")
Part = namedtuple("Part", "pages chapters")


class NoPages(ValueError):
  """There is nothing to work with."""


def read_incoming(folders, first_chapter=1):
  """Read the folders in this order and number their chapters from first_chapter on.

  The chapters are counted from the markers in the files, never from folder names, so a folder that was already
  merged keeps its chapters. The first page of every folder always starts a chapter.
  """
  pages, parts = [], {}
  chapter = first_chapter - 1
  for folder in folders:
    before = chapter
    images = list_images(folder)
    for i, file in enumerate(images):
      parsed = parse_page(file)
      starts_chapter = i == 0 or bool(parsed and parsed[1])
      if starts_chapter:
        chapter += 1
      pages.append((file, chapter if starts_chapter else None))
    parts[folder.name] = Part(len(images), chapter - before)
  if not pages:
    raise NoPages("No image files found in the selected folders.")
  return Incoming(pages, parts, chapter - first_chapter + 1)
