"""Give the chapters of a manga new numbers after one was added or changed. Used by new_chapter.py and kind.py."""
from core.chapters.marks import add_mark, apply_marks
from core.chapters.number import is_sub, sub_number
from core.pages import parse_page


def chapters_in_order(manga):
  """[(chapter, page number, file)] in page order. ValueError when a chapter is marked twice or in the wrong place."""
  for chapter, entries in manga.markers.items():
    if len(entries) > 1:
      raise ValueError(f"Chapter {chapter} has more than one marker.")
  found = sorted(((chapter, *entries[0]) for chapter, entries in manga.markers.items()), key=lambda entry: entry[1])
  for (chapter, _page, _file), (following, _next_page, _next_file) in zip(found, found[1:]):
    if following < chapter:
      raise ValueError(f"Chapter {following} starts after chapter {chapter}.")
  return found


def number_again(entries):
  """New numbers for [(file, old number or None, sub)] in page order. Returns [(file, old number, new number)].

  old number: None for a new chapter. sub: what the chapter is from now on.
  Sub chapters are counted from .5 on behind their full chapter. Full chapters keep their number, or move by one when a
  full chapter in front of them was added or taken away. A chapter that has no marker keeps its place in the count.
  """
  numbered = []
  full = shift = subs = 0
  for file, old, sub in entries:
    if sub:
      if old is not None and not is_sub(old):
        shift -= 1                     # was a full chapter
      elif old is not None and int(old) + shift > full:
        full, subs = int(old) + shift, 0                 # its full chapter has no marker: it stays with that one
      subs += 1
      new = sub_number(full, subs)
    else:
      if old is not None and not is_sub(old):
        full = old + shift
      else:
        full += 1
        if old is None or int(old) + shift < full:      # else it takes the place of its own chapter, which has no marker
          shift += 1
      subs, new = 0, full
    numbered.append((file, old, new))
  return numbered


def marks_for(numbered):
  """The marks {page number: chapter} for the result of number_again."""
  marks = {}
  for file, _old, new in numbered:
    add_mark(marks, parse_page(file)[0], new)
  return marks


def apply_plan(plan):
  """Save the chapters, then rename the folder. plan: has manga, marks and renamed_folder.

  Raises OSError when nothing was changed. Returns the error when only the folder could not be renamed.
  """
  apply_marks(plan.manga, plan.marks)
  if plan.renamed_folder is not None:
    try:
      plan.manga.folder.rename(plan.renamed_folder)
    except OSError as exc:
      return exc
  return None
