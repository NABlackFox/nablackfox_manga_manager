"""Merged manga: folders whose name ends in "Chapters 1-N"."""
import re


def chapters_in_name(folder):
  """N for a folder named "... Chapters 1-N", else None. This is also how a merged manga is recognised."""
  match = re.search(r"Chapters\s+1-(\d+)\s*$", folder.name)
  return int(match.group(1)) if match else None


def chapter_count(manga):
  """How many chapters a manga (MangaPages) holds: the N in its name or its highest marker, whichever is higher.

  The name can be behind (a marker was set by hand, or the folder could not be renamed) and the markers can be
  behind (a chapter that has no marker), so neither is enough alone.
  """
  return max(chapters_in_name(manga.folder) or 0, max(manga.markers, default=0))


def editable_chapter_count(manga):
  """How many chapters can get a marker.

  A merged manga offers the chapters it holds. Any other folder offers one more, so a first marker can be set.
  """
  count = chapter_count(manga)
  return count if chapters_in_name(manga.folder) else count + 1


def name_for(name, chapters):
  """The folder name with its "Chapters 1-N" ending changed, or added when there is none. The rest stays as it is."""
  match = re.search(r"^(.*Chapters\s+1-)\d+\s*$", name)
  return f"{match.group(1)}{chapters}" if match else f"{name} Chapters 1-{chapters}"


def renamed_for(folder, chapters):
  """The folder path with the name for this many chapters. None when that name is taken."""
  new_folder = folder.with_name(name_for(folder.name, chapters))
  return None if new_folder.exists() else new_folder


def merged_name(first_name, chapters):
  """The folder name for a new merged manga, made from the name of its first folder."""
  ending = f"Chapters 1-{chapters}"
  already = re.match(r"^(.*?)\s*Chapters\s+1-\d+\s*$", first_name)
  if already and already.group(1).strip():
    return f"{already.group(1).strip()} {ending}"       # already merged: only the chapter range changes

  # "nhentai-123 - (C94) [Author] Title [English]"  ->  "[Author] 123 Title"
  match = re.match(r"^nhentai-(\d+)\s*-\s*[^\[]*(\[[^\]]*\])\s*(.*)$", first_name)
  if not match:
    return f"{first_name} {ending}"                     # any other name is kept, so the result can be recognised
  code, author, title = match.groups()
  title = re.split(r"[\[{]", title, maxsplit=1)[0]
  title = re.sub(r"\s+", " ", title).strip()
  name = " ".join(part for part in (author, code, title) if part)
  name = re.sub(r'[<>:"/\\|?*]', "", name)
  return f"{name} {ending}".rstrip(". ")
