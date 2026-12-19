"""Find manga whose folder name does not fit their chapter markers ("Chapters 1-3", but 4 chapters are marked).

check_library only looks. fix renames one folder. Page files are never changed here.
"""
from collections import namedtuple

from core.chapters.merged_folder import chapters_in_name, name_for, sub_chapters
from core.chapters.number import FIRST_SUB, PROLOGUE, make_number
from core.files import list_subfolders
from core.pages import MangaPages

# new_name: what the folder should be called, or None when somebody has to look at the manga first
# why:      one sentence for the user
# sure:     False when the new name counts fewer chapters: then maybe the name is right and a marker is missing
Finding = namedtuple("Finding", "folder new_name why sure")


def check_library(library):
  """A Finding for every manga that is not right, author by author."""
  found = (check_folder(folder) for author in list_subfolders(library) for folder in list_subfolders(author))
  return [finding for finding in found if finding is not None]


def check_folder(folder):
  """The Finding of one manga, or None when its name is right."""
  manga, in_name = MangaPages(folder), chapters_in_name(folder)
  if not manga.markers:
    return _look(folder, f"The name says Chapters 1-{in_name}, but no chapter is marked.") if in_name else None
  if problem := _marker_problem(manga.markers):
    return _look(folder, problem)

  marked = int(max(manga.markers))                              # only full chapters count
  if marked == PROLOGUE:
    return _look(folder, f"The name says Chapters 1-{in_name}, but only the prologue is marked.") if in_name else None
  if in_name == marked or (marked == 1 and not in_name):       # a single chapter needs no "Chapters 1-1"
    return None
  if marked == 1 and not sub_chapters(manga):
    return _look(folder, f"The name says Chapters 1-{in_name}, but only chapter 1 is marked.")
  new_name = name_for(folder.name, marked)
  if folder.with_name(new_name).exists():
    return _look(folder, f'It should be called "{new_name}", but that folder already exists.')
  if not in_name:
    return Finding(folder, new_name, f"{marked} chapters are marked, the name does not say so.", True)
  return Finding(folder, new_name, f"{'1 chapter is' if marked == 1 else f'{marked} chapters are'} marked, the name says {in_name}.",
                 marked > in_name)


def fix(finding):
  """Rename the folder. Returns the error, or None when it worked."""
  try:
    finding.folder.rename(finding.folder.with_name(finding.new_name))
    return None
  except OSError as exc:
    return exc


def _look(folder, why):
  return Finding(folder, None, why, False)


def _marker_problem(markers):
  """What is wrong with the markers {chapter: [(page number, file)]}, or None.

  They must be 1, 2, 3 ... in page order, maybe with a prologue (0) in front, and with sub chapters 2.5, 2.6 ... behind their full chapter.
  """
  before = None
  for chapter in _expected(markers):
    if chapter not in markers:
      return f"Chapter {chapter} has no marker."
    if len(markers[chapter]) > 1:
      return f"Chapter {chapter} is marked more than once."
    if before is not None and markers[chapter][0][0] <= markers[before][0][0]:
      return f"Chapter {chapter} starts before chapter {before}."
    before = chapter
  return None


def _expected(markers):
  """Every chapter there has to be, up to the last one that is marked."""
  for full in range(min(1, int(min(markers))), int(max(markers)) + 1):
    yield full
    subs = [number for number in (make_number(full, tenth) for tenth in range(FIRST_SUB, 10)) if number <= max(markers)]
    last = max((number for number in subs if number in markers), default=0)
    yield from (number for number in subs if number <= last)
