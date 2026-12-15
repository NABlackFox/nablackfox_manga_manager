"""The parts that the three Edit Merged Chapters screens have in common.

Every one of them does this: choose the merged manga, make a Change (core/chapters/edit_merged.py), show it with the
print_ functions here, ask, and hand it to apply_and_finish. The questions are the steps of ask_steps.
"""
from collections import namedtuple

from core.chapters.edit_merged import ChangeError, apply_change
from core.chapters.merged_folder import chapters_in_name
from core.files import list_subfolders
from core.pages import MangaPages
from terminal.shared.prompts import ask_one, pause, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, YELLOW, chapter_text, counted


# The chosen merged manga (MangaPages) and the folders that can go into it. From index `split` on the folders are merged
# manga themselves (shown in a separate group).
Picked = namedtuple("Picked", "manga folders split")


def find_folders(screen):
  """(all folders of the author, the merged ones), or None after saying that there are not enough."""
  folders = list_subfolders(screen.library / screen.author)
  merged = [folder for folder in folders if chapters_in_name(folder)]
  if not merged or len(folders) < 2:
    show_message(screen, "You need a merged folder (name ending in 'Chapters 1-X')", "and a folder with the new chapter.")
    return None
  return folders, merged


def ask_merged_manga(screen, folders, merged, allow_empty=False):
  """Let the user pick a merged manga. Returns a Picked, or None to go back."""
  while True:
    folder = ask_one(screen, merged, "Enter the number of the already merged manga folder.")
    if folder is None:
      return None
    manga = MangaPages(folder)
    if manga.numbered or allow_empty:
      break
    show_message(screen, f"{RED}No numbered pages in that folder.{RESET}")
  plain = [f for f in folders if f not in merged]
  return Picked(manga, plain + [f for f in merged if f != folder], len(plain))


# ---------- showing a Change before the question ----------

def print_new_chapters(change):
  """The new folders with the chapters and pages they become."""
  digits = change.splice.digits
  page, chapter = change.splice.start, change.first_chapter
  for folder in change.new_folders:
    pages, chapters, subs = change.incoming.parts[folder.name]
    if not pages:
      print(f"  {CYAN}{folder.name}{RESET} {DIM}(no images, adds no chapter){RESET}")
      continue
    label = f"Chapter {chapter}" if chapters == 1 else f"Chapters {chapter}-{chapter + chapters - 1}"
    inside = f", {counted(subs, 'sub chapter')}" if subs else ""
    print(f"  {YELLOW}{label}{RESET}  {CYAN}{folder.name}{RESET}"
          f" {DIM}({counted(pages, 'page')}{inside}, pages {page:0{digits}d}-{page + pages - 1:0{digits}d}){RESET}")
    page += pages
    chapter += chapters


def print_shift(change):
  """How the pages after the change move."""
  digits, delta = change.splice.digits, change.splice.delta
  after = [number for number in change.manga.pages if number > change.splice.end]
  if not after:
    print(f"  {DIM}No pages after it, nothing to shift.{RESET}")
  elif delta == 0:
    print(f"  {DIM}Same length, nothing to shift.{RESET}")
  else:
    first, last = min(after), max(after)
    print(f"  {BOLD}Shift{RESET}   pages {first:0{digits}d}-{last:0{digits}d} become "
          f"{first + delta:0{digits}d}-{last + delta:0{digits}d} {DIM}({delta:+d}){RESET}")


def print_totals(change):
  """The page count before and after, and a warning when all pages get one more digit."""
  before, splice = len(change.manga.numbered), change.splice
  print(f"\n  {before} pages -> {before + splice.delta} pages in total.")
  if change.subs:
    print(f"  {chapter_text(change.count + change.added, change.subs)} in total.")
  if splice.repad:
    print(f"\n  {YELLOW}The page count now needs {splice.digits} digits, so all {before} existing pages "
          f"are renamed to {splice.digits} digits.{RESET}")


def print_folder_name(change):
  if change.renamed_folder is not None:
    print(f"\n  {BOLD}New folder name{RESET}\n\n  {GREEN}{change.renamed_folder.name}{RESET}")
  else:
    print(f"\n  {YELLOW}The folder will not be renamed (no 'Chapters 1-N' ending, or the new name exists).{RESET}")


# ---------- doing it ----------

def apply_and_finish(change, done_text):
  """Do the change and show what happened."""
  print()
  try:
    result = apply_change(change, progress=lambda done, total: print(f"\r  Copying pages... {done}/{total}", end="", flush=True))
  except ChangeError as exc:
    label = {"splice": "Failed: ", "count": "Warning: ", "meta": ""}[exc.step]
    print(f"\n\n  {RED}{label}{exc}{RESET}")
    print(f"  {exc.hint}\n")
    pause()
    return

  print("\n")
  if result.id_count:
    print(f"  {GREEN}OK{RESET}      meta.json updated {DIM}({counted(result.id_count, 'gallery id')}){RESET}")
  for item, error in result.recycled:
    if error is None:
      print(f"  {GREEN}OK{RESET}      {item.name}")
    else:
      print(f"  {RED}FAILED{RESET}  {item.name} ({error})")
  if change.renamed_folder is not None:
    if result.rename_error is None:
      print(f"  {GREEN}Renamed{RESET}  {change.renamed_folder.name}")
    else:
      print(f"  {RED}Could not rename the merged folder ({result.rename_error}){RESET}")
  print(f"\n  {GREEN}Done!{RESET} {done_text}\n")
  pause()
