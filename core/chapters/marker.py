"""Change the page where a chapter starts. Only the names of two pages change."""
from core.pages import parse_page, with_marker


def check_start(manga, chapter, start):
  """Raise ValueError if the chapter cannot start at this page."""
  if start not in manga.pages:
    raise ValueError(f"Page {start} does not exist in this folder.")
  if len(manga.pages[start]) > 1:
    raise ValueError(f"Page {start} exists more than once (different extensions).")
  for other, entries in manga.markers.items():
    for number, _file in entries:
      if other < chapter and number >= start:
        raise ValueError(f"Chapter {other} starts at page {number}, so chapter {chapter} must start after it.")
      if other > chapter and number <= start:
        raise ValueError(f"Chapter {other} starts at page {number}, so chapter {chapter} must start before it.")


def plan_marker(manga, chapter, start):
  """The renames [(file, new path)] that make `start` the first page of the chapter. Empty when it already is."""
  check_start(manga, chapter, start)
  renames = [(file, with_marker(file, None)) for number, file in manga.markers.get(chapter, []) if number != start]
  first_page = manga.pages[start][0]
  if parse_page(first_page)[1] != chapter:
    renames.append((first_page, with_marker(first_page, chapter)))
  return renames
