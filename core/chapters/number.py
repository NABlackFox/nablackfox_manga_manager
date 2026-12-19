"""Chapter numbers. A full chapter is a whole number (2), a sub chapter is 2.5, 2.6 ... 2.9.
Chapter 0 is the prologue: there is at most one, in front of chapter 1, and it has no sub chapters.

A sub chapter belongs to the full chapter before it. Everything that calculates with these numbers is in this file;
comparing, sorting and showing them works as with any other number.
"""
import re

PROLOGUE = 0                  # careful: 0 counts as False, so always ask "is not None" for "is there a chapter"
FIRST_SUB = 5                 # the first sub chapter of 2 is 2.5
MAX_SUBS = 5                  # and the last one is 2.9


def make_number(full, tenth=None):
  """2 -> 2, (2, 5) -> 2.5. Always made from the written number, so 2.6 is the same 2.6 everywhere."""
  return float(f"{full}.{tenth}") if tenth else int(full)


def is_sub(chapter):
  return chapter != int(chapter)


def sub_number(full, position):
  """The number of the 1st, 2nd ... sub chapter of a full chapter."""
  if position > MAX_SUBS:
    raise ValueError(f"Chapter {full} already has {MAX_SUBS} sub chapters ({full}.5 to {full}.9). More are not possible.")
  return make_number(full, FIRST_SUB + position - 1)


def moved(chapter, by):
  """The number after `by` full chapters were put in front of it: 3 -> 4, 3.5 -> 4.5."""
  return make_number(int(chapter) + by, round(chapter * 10) % 10)


def parse_chapter(text, chapters):
  """The chapter that was typed ("2" or "2.5"). ValueError when it is not one of `chapters`."""
  match = re.fullmatch(r"(\d+)(?:\.(\d))?", text.strip())
  chapter = make_number(*match.groups()) if match else None
  if chapter not in chapters:
    raise ValueError(f"Enter a chapter from {int(min(chapters, default=1))} to {int(max(chapters, default=0))}.")
  return chapter
