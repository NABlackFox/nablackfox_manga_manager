import re
import shutil
from send2trash import send2trash
from terminal.shared.utils import list_images, page_name
from terminal.author_menu.shared.chapter_ranges import mark_merged_pages

def build_merged_name(first_name, chapter_count):
  """Build output folder name from the first chapter's folder name."""
  chapters = f"Chapters 1-{chapter_count}"
  already = re.match(r"^(.*?)\s*Chapters\s+1-\d+\s*$", first_name)
  if already and already.group(1).strip():
    # the first folder is already merged: keep its name, only the chapter range changes
    return f"{already.group(1).strip()} {chapters}"

  match = re.match(
      r"^nhentai-(\d+)\s*-\s*[^\[]*(\[[^\]]*\])\s*(.*)$", first_name
  )
  if not match:
    # any other name is kept as it is, so the result can always be recognised
    return f"{first_name} {chapters}"

  code, author, rest = match.groups()
  rest = re.split(r"[\[{]", rest, maxsplit=1)[0]
  rest = re.sub(r"\s+", " ", rest).strip()

  name = " ".join(part for part in (author, code, rest) if part)
  name = re.sub(r'[<>:"/\\|?*]', "", name)
  return f"{name} {chapters}".rstrip(". ")

def build_plan(folders):
  """List every page to copy as (source file, folder name), folder by folder."""
  plan = []
  for folder in folders:
    plan.extend((img, folder.name) for img in list_images(folder))
  return plan

def count_chapters(plan):
  """(total chapters, {folder name: chapters}) the merged result will have, read from the markers."""
  marked, counts = mark_merged_pages(plan)
  return sum(counts.values()), counts

def copy_pages(plan, output_folder):
  """Copy the pages into output_folder, numbered continuously from 1.

  The first page of every chapter is named like 001-chapter1.png. Chapter markers already in the
  source files are kept and renumbered to continue across the folders (3 + 2 chapters -> 1-5).
  """
  width = max(3, len(str(len(plan))))
  output_folder.mkdir(parents=True, exist_ok=True)
  marked, _counts = mark_merged_pages(plan)
  for number, (file, chapter) in enumerate(marked, start=1):
    shutil.copy2(file, output_folder / page_name(number, width, file.suffix, chapter))
    yield number, len(plan)

def recycle_folders(folders):
  """Send each folder to the recycle bin."""
  for folder in folders:
    try:
      send2trash(str(folder))
      error = None
    except Exception as exc:
      error = exc
    yield folder, error