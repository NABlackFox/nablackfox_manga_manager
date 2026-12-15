"""Where chapters start and end, worked out from the markers of a manga (MangaPages)."""
from core.chapters.number import is_sub


def chapter_start(manga, chapter):
  """The first page of a chapter."""
  entries = manga.markers.get(chapter)
  if not entries:
    raise ValueError(f"Chapter {chapter} has no marker. Set it first with 'Edit chapter marker'.")
  if len(entries) > 1:
    raise ValueError(f"Chapter {chapter} has more than one marker.")
  return entries[0][0]


def chapter_pages(manga, chapter, count):
  """(first page, last page) of a chapter, without its sub chapters. count: how many full chapters the manga has."""
  start, full = chapter_start(manga, chapter), int(chapter)
  own_subs = [other for other in manga.markers if other > chapter and is_sub(other) and int(other) == full]
  following = min(own_subs) if own_subs else full + 1 if full < count else None
  end = chapter_start(manga, following) - 1 if following else manga.last_page
  if end < start:
    raise ValueError(f"The markers of chapter {chapter} and the next one are out of order.")
  return start, end
