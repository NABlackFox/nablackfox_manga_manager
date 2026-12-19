"""Make a full chapter a sub chapter of the one before it (3 -> 2.5), or a sub chapter a full one (2.5 -> 3).

First plan_kind, which changes nothing, then renumber.apply_plan.
"""
from collections import namedtuple

from core.chapters.merged_folder import chapter_count, chapters_in_name, name_for, renamed_for
from core.chapters.number import PROLOGUE, is_sub
from core.chapters.renumber import chapters_in_order, marks_for, number_again
from core.pages import MangaPages

# manga: MangaPages, number: what the chapter is called afterwards, marks: {page number: chapter} afterwards
# moved: [(old number, new number)] of every chapter that gets another one
# renamed_folder: the new folder path, or None when the name stays. name_taken: the name it should get but cannot, or ""
KindChange = namedtuple("KindChange", "manga number marks moved renamed_folder name_taken")


def plan_kind(folder, chapter, sub):
  """chapter: its number now, sub: what it should be. ValueError with a text for the user when that is not possible."""
  manga = MangaPages(folder)
  order = chapters_in_order(manga)
  place = next((i for i, entry in enumerate(order) if entry[0] == chapter), None)
  if place is None:
    raise ValueError(f"Chapter {chapter} has no marker. Set its first page first.")
  if is_sub(chapter) == sub:
    raise ValueError(f"Chapter {chapter} already is a {'sub' if sub else 'full'} chapter.")
  if sub:
    _check_can_be_sub(order, place)

  numbered = number_again([(file, number, sub if i == place else is_sub(number)) for i, (number, _page, file) in enumerate(order)])
  # One full chapter less, also when the name counts chapters that have no marker.
  full_chapters = chapter_count(manga) - 1 if sub else max(chapters_in_name(folder) or 0, *(int(new) for _file, _old, new in numbered))
  renamed_folder, name_taken = _folder_name(folder, full_chapters)
  moved = [(old, new) for _file, old, new in numbered if old != new]
  return KindChange(manga, numbered[place][2], marks_for(numbered), moved, renamed_folder, name_taken)


def _check_can_be_sub(order, place):
  chapter = order[place][0]
  if place == 0:
    raise ValueError(f"Chapter {chapter} is the first one. A sub chapter needs a full chapter before it.")
  if int(order[place - 1][0]) != chapter - 1:
    raise ValueError(f"Chapter {chapter - 1} has no marker. Set its first page first.")
  if order[place - 1][0] == PROLOGUE:
    raise ValueError(f"Chapter {chapter} comes right after the prologue, and a prologue has no sub chapters.")
  own = [number for number, _page, _file in order if is_sub(number) and int(number) == chapter]
  if own:
    raise ValueError(f"Chapter {chapter} has sub chapters of its own ({', '.join(map(str, own))}). Make them full chapters first.")


def _folder_name(folder, chapters):
  """(new path or None, the name that is taken or "")."""
  in_name = chapters_in_name(folder)
  if chapters == in_name or (not in_name and chapters < 2):      # a single chapter does not get a "Chapters 1-1"
    return None, ""
  new_folder = renamed_for(folder, chapters)
  return (new_folder, "") if new_folder else (None, name_for(folder.name, chapters))
