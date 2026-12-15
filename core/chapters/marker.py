"""Change the page where a chapter starts."""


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
  """The marks of the manga with `start` as the first page of the chapter. None when it already is.

  Give them to marks.apply_marks.
  """
  check_start(manga, chapter, start)
  if [number for number, _file in manga.markers.get(chapter, [])] == [start]:
    return None
  return {**{page: other for page, other in manga.marks().items() if other != chapter}, start: chapter}


def marker_text(manga, chapter, start):
  """What changes, for the question: "Chapter 2: page 3 → page 5"."""
  now = ", ".join(str(number) for number, _file in manga.markers.get(chapter, []))
  return f"Chapter {chapter}: page {now} → page {start}" if now else f"Chapter {chapter} starts at page {start}"
