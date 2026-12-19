"""The pages of a manga and how their files are named.

A page is "0001.png" (older ones "001.png" are read just the same). Where the chapters start is saved in the meta.json, see core/chapters/marks.py.

Older manga have it in the file names instead: "007-chapter2.png", or "009-chapter2-5.png" for sub chapter 2.5. These names
are still read, but no longer made. Every rule about page names is in this file.
"""
import re

from core.chapters.marks import add_mark, read_marks
from core.chapters.number import make_number
from core.files import list_images

PAGE_RE = re.compile(r"^(\d+)(?:-chapter(\d+)(?:-([5-9]))?)?$", re.IGNORECASE)
MIN_DIGITS = 4                # 0001, 0002 ... (more digits only for 10000+ pages)

# What the first page can be called, the best name first. It is the cover of the manga.
FIRST_PAGE_NAMES = ("1", "01", "001", "0001", "1-chapter1", "01-chapter1", "001-chapter1", "0001-chapter1")


def parse_page(file):
  """(page number, chapter in the file name or None), or None when it is not named like a page.

  Use MangaPages.chapter_of for the chapter: it knows both places.
  """
  match = PAGE_RE.match(file.stem)
  if not match:
    return None
  number, full, tenth = match.groups()
  return int(number), make_number(full, tenth) if full else None


def page_name(number, digits, suffix):
  """Build a page file name, e.g. 0007.png."""
  return f"{number:0{digits}d}{suffix}"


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

  The markers come from the meta.json. Only when it has none of ours, from the file names.
  """

  def __init__(self, folder):
    self.folder = folder
    self.images = list_images(folder)
    self.numbered, self.pages, self.markers = [], {}, {}
    self._chapters, saved = {}, read_marks(folder)
    for file in self.images:
      parsed = parse_page(file)
      if parsed is None:
        continue
      number, chapter = parsed
      if saved is not None:
        chapter = saved.get(number) if number not in self.pages else None      # 001.png and 001.jpg: the first one counts
      self.numbered.append((number, file))
      self.pages.setdefault(number, []).append(file)
      if chapter is not None:
        self._chapters[file] = chapter
        self.markers.setdefault(chapter, []).append((number, file))

  def chapter_of(self, file):
    """The chapter that starts on this page, or None."""
    return self._chapters.get(file)

  def marks(self):
    """{page number: chapter}, the form that is saved (see marks.py). ValueError when two chapters start on one page."""
    marks = {}
    for number, file in self.numbered:
      if file in self._chapters:
        add_mark(marks, number, self._chapters[file])
    return marks

  def plain_renames(self):
    """The renames [(file, new path)] that take old markers out of the file names. Empty for a manga without them."""
    old = [(PAGE_RE.match(file.stem), file) for _number, file in self.numbered]
    return [(file, file.with_name(match.group(1) + file.suffix)) for match, file in old if match.group(2)]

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
