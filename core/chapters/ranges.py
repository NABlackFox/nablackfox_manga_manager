"""Where chapters start and end, worked out from the markers of a manga (MangaPages)."""


def chapter_start(manga, chapter):
  """The first page of a chapter."""
  entries = manga.markers.get(chapter)
  if not entries:
    raise ValueError(f"Chapter {chapter} has no marker. Set it first with 'Edit chapter marker'.")
  if len(entries) > 1:
    raise ValueError(f"Chapter {chapter} has more than one marker.")
  return entries[0][0]


def chapter_pages(manga, chapter, count):
  """(first page, last page) of a chapter. count: how many chapters the manga has."""
  start = chapter_start(manga, chapter)
  end = chapter_start(manga, chapter + 1) - 1 if chapter < count else manga.last_page
  if end < start:
    raise ValueError(f"The markers of chapter {chapter} and the next one are out of order.")
  return start, end
