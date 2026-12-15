"""The pages of a manga and how their files are named.

A page is "001.png". The first page of a chapter carries a marker: "007-chapter2.png", or "009-chapter2-5.png" for sub
chapter 2.5 (with a dash, so nothing mistakes ".5" for a file ending).
Every rule about these names is in this file.
"""
import re

from core.chapters.number import make_number
from core.files import list_images

PAGE_RE = re.compile(r"^(\d+)(?:-chapter(\d+)(?:-([5-9]))?)?$", re.IGNORECASE)
MIN_DIGITS = 3                # 001, 002 ... (more digits only for 1000+ pages)

# What the first page can be called, the best name first. It is the cover of the manga.
FIRST_PAGE_NAMES = ("1", "01", "001", "1-chapter1", "01-chapter1", "001-chapter1")


def parse_page(file):
  """(page number, chapter number or None) of a page file, or None when it is not named like a page."""
  match = PAGE_RE.match(file.stem)
  if not match:
    return None
  number, full, tenth = match.groups()
  return int(number), make_number(full, tenth) if full else None


def page_name(number, digits, suffix, chapter=None):
  """Build a page file name, e.g. 007.png, 007-chapter2.png or 007-chapter2-5.png."""
  marker = f"-chapter{chapter}".replace(".", "-") if chapter else ""
  return f"{number:0{digits}d}{marker}{suffix}"


def with_marker(file, chapter):
  """The path of a page with another chapter marker (or without one when chapter is None)."""
  digits = PAGE_RE.match(file.stem).group(1)
  return file.with_name(page_name(int(digits), len(digits), file.suffix, chapter))


def find_cover(folder):
  """The picture that stands for a manga: its first page, or its first picture when no page is numbered 1."""
  images = list_images(folder)
  by_name = {}
  for file in sorted(images, key=lambda f: (f.suffix.lower(), f.name.lower())):
    by_name.setdefault(file.stem, file)
  for name in FIRST_PAGE_NAMES:
    if name in by_name:
      return by_name[name]
  return images[0] if images else None


class MangaPages:
  """What is in a manga folder at this moment. Only looks, never changes anything.

  images    every picture, in reading order
  numbered  [(page number, file)], only the pictures that are named like a page
  pages     {page number: [files]}   more than one file means the number exists twice (001.png and 001.jpg)
  markers   {chapter: [(page number, file)]}   where each chapter starts
  """

  def __init__(self, folder):
    self.folder = folder
    self.images = list_images(folder)
    self.numbered, self.pages, self.markers = [], {}, {}
    for file in self.images:
      parsed = parse_page(file)
      if parsed is None:
        continue
      number, chapter = parsed
      self.numbered.append((number, file))
      self.pages.setdefault(number, []).append(file)
      if chapter:
        self.markers.setdefault(chapter, []).append((number, file))

  @property
  def last_page(self):
    return max(self.pages, default=0)

  @property
  def digits(self):
    """How many digits the longest page number is written with."""
    return max((len(PAGE_RE.match(file.stem).group(1)) for _number, file in self.numbered), default=MIN_DIGITS)

  @property
  def unnumbered(self):
    """How many pictures are not named like a page. They are left alone by every change."""
    return len(self.images) - len(self.numbered)

  @property
  def doubles(self):
    """Page numbers that exist more than once, with different extensions."""
    return sorted(number for number, files in self.pages.items() if len(files) > 1)
