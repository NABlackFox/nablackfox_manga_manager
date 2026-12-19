"""The pages of folders that are about to be put together, with the chapter numbers they get."""
from collections import namedtuple

from core.chapters.number import MAX_SUBS, PROLOGUE, is_sub, sub_number
from core.pages import MangaPages

# pages: [(file, chapter number or None)] in reading order, a number where a chapter starts
# parts: {folder name: Part}, chapters and subs: how many full chapters and sub chapters there are together
Incoming = namedtuple("Incoming", "pages parts chapters subs")
Part = namedtuple("Part", "pages chapters subs")


class NoPages(ValueError):
  """There is nothing to work with."""


def read_incoming(folders, first_chapter=1, keep_prologue=False):
  """Read the folders in this order and number their chapters from first_chapter on.

  The chapters are counted from the markers, never from folder names, so a folder that was already
  merged keeps its chapters and sub chapters. The first page of every folder always starts a full chapter.

  keep_prologue: the first page of all may stay chapter 0. Every other prologue becomes a full chapter, there can be only one.
  """
  pages, parts = [], {}
  chapter = first_chapter - 1
  for folder in folders:
    before, subs_here, subs = chapter, 0, 0              # subs: behind the current chapter
    manga = MangaPages(folder)
    for i, file in enumerate(manga.images):
      marker = manga.chapter_of(file)
      if keep_prologue and not pages and marker == PROLOGUE:
        pages.append((file, PROLOGUE))                   # the count stays, so the next one is chapter 1
      elif i and marker is not None and is_sub(marker) and subs < MAX_SUBS and chapter != PROLOGUE:
        subs, subs_here = subs + 1, subs_here + 1
        pages.append((file, sub_number(chapter, subs)))
      elif i == 0 or marker is not None:
        chapter, subs = chapter + 1, 0
        pages.append((file, chapter))
      else:
        pages.append((file, None))
    parts[folder.name] = Part(len(manga.images), chapter - before, subs_here)
  if not pages:
    raise NoPages("No image files found in the selected folders.")
  return Incoming(pages, parts, chapter - first_chapter + 1, sum(part.subs for part in parts.values()))
