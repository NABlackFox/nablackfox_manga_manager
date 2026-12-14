import re
from collections import namedtuple
from terminal.shared.utils import list_images, parse_page

# Read-only helpers: look at a merged folder, never change it.

MergedInfo = namedtuple(
    "MergedInfo", "all_images existing last_number existing_width ignored"
)

def scan_merged_folder(folder):
  """Read the numbered pages of an already merged folder."""
  all_images = list_images(folder)
  existing = []
  for f in all_images:
    parsed = parse_page(f)
    if parsed:
      existing.append((parsed[0], f))

  if existing:
    last_number = max(number for number, _ in existing)
    existing_width = max(len(re.match(r"\d+", f.stem).group()) for _, f in existing)
  else:
    last_number = 0
    existing_width = 3

  ignored = len(all_images) - len(existing)
  return MergedInfo(all_images, existing, last_number, existing_width, ignored)

def read_pages(folder):
  """Return ({page number: [files]}, {chapter: [(page number, file)]})."""
  pages = {}
  markers = {}
  for file in list_images(folder):
    parsed = parse_page(file)
    if not parsed:
      continue
    number, chapter = parsed
    pages.setdefault(number, []).append(file)
    if chapter:
      markers.setdefault(chapter, []).append((number, file))
  return pages, markers

def merged_chapter_count(folder):
  """Return X for a folder named '... Chapters 1-X', else None."""
  match = re.search(r"Chapters\s+1-(\d+)\s*$", folder.name)
  return int(match.group(1)) if match else None

def list_merged_folders(folders):
  return [f for f in folders if merged_chapter_count(f)]

def chapter_count(folder, markers):
  """How many chapters a folder holds: the X in its name or its highest marker, whichever is higher.

  The name can be behind (the reader adds markers without renaming the folder) and the markers can be
  behind (a chapter that has no marker), so neither is enough alone.
  """
  return max(merged_chapter_count(folder) or 0, max(markers, default=0))

def build_updated_folder(merged_folder, chapter_total):
  """Return the folder path with its 'Chapters 1-X' ending changed to chapter_total.

  None when the name has no 'Chapters 1-X' ending or the new name is taken.
  """
  match = re.search(r"^(.*Chapters\s+1-)\d+\s*$", merged_folder.name)
  if not match:
    return None
  new_folder = merged_folder.with_name(f"{match.group(1)}{chapter_total}")
  return None if new_folder.exists() else new_folder

def has_numbered_pages(folder):
  """True if the folder holds at least one page like 001.png (any folder name)."""
  return any(parse_page(f) for f in list_images(folder))

def marker_chapter_count(folder, markers):
  """How many chapters 'Edit chapter marker' offers for a folder of any name.

  A folder named '... Chapters 1-X' offers the chapters it holds. Any other folder offers one more, so a
  first marker can always be set.
  """
  count = chapter_count(folder, markers)
  return count if merged_chapter_count(folder) else count + 1
