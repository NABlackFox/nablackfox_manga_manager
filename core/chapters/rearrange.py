"""Put the chapters of a manga in another order, for example after merging in the wrong one.

The chapter numbers stay where they are and the pages move between them: when 1 and 1.5 trade places, the pages of 1.5
become chapter 1 and the pages of 1 become chapter 1.5. So there are as many chapters as before, and the folder keeps its name.
"""
import re
from collections import namedtuple

from core.chapters.marks import rename_and_mark
from core.chapters.merged_folder import all_chapters
from core.chapters.number import parse_chapter
from core.chapters.renumber import chapters_in_order
from core.pages import MIN_DIGITS, page_name

# One chapter as it is now. numbers, files: its pages in reading order
Block = namedtuple("Block", "chapter numbers files")

# renames: [(file, new path)], marks: {page number: chapter} afterwards, lines: what changes, one sentence each
Plan = namedtuple("Plan", "manga renames marks lines")


def can_rearrange(manga):
  """There are two chapters. Sub chapters and the prologue count too."""
  return len(all_chapters(manga)) >= 2


def read_blocks(manga):
  """The chapters with their pages, in reading order. ValueError when it is not clear which pages belong to a chapter."""
  if not can_rearrange(manga):
    raise ValueError("This manga needs at least two chapters.")
  if manga.doubles:
    raise ValueError(f"Page {manga.doubles[0]} exists more than once (different extensions). Delete or rename one of the files first.")
  if missing := [chapter for chapter in all_chapters(manga) if chapter not in manga.markers]:
    raise ValueError(f"Chapter {missing[0]} has no start page. Set it first.")
  pages, starts = sorted(manga.numbered), chapters_in_order(manga)
  ends = [start for _chapter, start, _file in starts[1:]] + [manga.last_page + 1]
  blocks = []
  for (chapter, start, _file), end in zip(starts, ends):
    own = [(number, file) for number, file in pages if start <= number < end]
    blocks.append(Block(chapter, [number for number, _file in own], [file for _number, file in own]))
  return blocks


def parse_order(manga, text):
  """The chapters that were typed: "2 1 3" or "1-4 6 5 7". A range also has the sub chapters in it."""
  chapters, order = all_chapters(manga), []
  for part in re.split(r"[,\s]+", text.strip()):
    first, dash, last = part.partition("-")
    first = parse_chapter(first, chapters)
    last = parse_chapter(last, chapters) if dash else first
    if last < first:
      raise ValueError(f'"{part}" is not a valid range.')
    order += [chapter for chapter in chapters if first <= chapter <= last]
  return order


def _check_order(chapters, order):
  if twice := [chapter for chapter in order if order.count(chapter) > 1]:
    raise ValueError(f"Chapter {twice[0]} is in the new order more than once.")
  if unknown := [chapter for chapter in order if chapter not in chapters]:
    raise ValueError(f"There is no chapter {unknown[0]} in this manga.")
  if missing := [chapter for chapter in chapters if chapter not in order]:
    raise ValueError(f"Chapter {missing[0]} is missing in the new order.")
  if order == chapters:
    raise ValueError("That is the order the chapters already have.")


def plan_rearrange(manga, order):
  """order: the chapters of now, in the order they should be read. Changes nothing. ValueError says what is wrong."""
  blocks = read_blocks(manga)
  _check_order([block.chapter for block in blocks], order)
  by_chapter = {block.chapter: block for block in blocks}

  # Pages in front of the first chapter stay. The others share the page numbers that are there now, so a gap stays a gap.
  numbers = [number for block in blocks for number in block.numbers]
  targets = {file: number for number, file in manga.numbered}
  marks, lines, done = {}, [], 0
  for place, chapter in zip(blocks, order):
    block = by_chapter[chapter]
    new_numbers = numbers[done:done + len(block.files)]
    done += len(block.files)
    targets.update(zip(block.files, new_numbers))
    marks[new_numbers[0]] = place.chapter
    if block is not place:
      lines.append(f"Chapter {block.chapter} ({_pages(block.numbers)}) becomes chapter {place.chapter} ({_pages(new_numbers)})")
    elif block.numbers != new_numbers:
      lines.append(f"Chapter {block.chapter} stays chapter {place.chapter}, {_pages(block.numbers)} become{'s' if len(block.files) == 1 else ''} {_pages(new_numbers)}")

  # Every page gets a name without an old -chapter ending
  digits = max(MIN_DIGITS, manga.digits)
  renames = [(file, file.with_name(page_name(number, digits, file.suffix))) for file, number in targets.items()]
  return Plan(manga, [(file, target) for file, target in renames if file != target], marks, lines)


def _pages(numbers):
  return f"page {numbers[0]}" if len(numbers) == 1 else f"pages {numbers[0]}-{numbers[-1]}"


def apply_rearrange(plan):
  """Rename the pages and save the chapters. Both, or nothing (OSError)."""
  rename_and_mark(plan.manga.folder, plan.renames, plan.marks)
