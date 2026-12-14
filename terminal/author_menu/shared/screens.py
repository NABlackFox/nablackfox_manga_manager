from terminal.shared.utils import (
    BOLD, CYAN, DIM, GREEN, RED, YELLOW, RESET,
    clear_screen, print_header, print_title
)
from core.chapters.edit_merged import ChangeError, apply_change
from core.chapters.merged_folder import chapter_count, chapters_in_name
from core.files import list_subfolders
from core.pages import MangaPages
from terminal.shared.prompts import (
    ask_single_folder, message_screen, read_confirm, pause
)

# Things that show something, and the flow every "Edit Merged Chapters" page shares.

def show_chapters(author, manga, count, manga_root, title, prompt_text, error=""):
  """List chapters 1..count with the page each one starts at."""
  clear_screen()
  print_header(manga_root, f"Library: {manga_root}")
  print_title(title, author)
  print(f"  {GREEN}{manga.folder.name}{RESET}\n")
  digits = len(str(count))
  for chapter in range(1, count + 1):
    entries = manga.markers.get(chapter)
    if entries:
      number, file = entries[0]
      print(f"  {YELLOW}{chapter:>{digits}}{RESET}  starts at page {number}  {DIM}({file.name}){RESET}")
    else:
      print(f"  {YELLOW}{chapter:>{digits}}{RESET}  {DIM}no marker{RESET}")
  print(f"\n  {DIM}{prompt_text}  Esc to go back.{RESET}\n")
  if error:
    print(f"  {RED}{error}{RESET}\n")

def choose_merged_manga(author, manga_root, title, allow_empty=False):
  """Let the user pick a merged manga. Returns (its MangaPages, the folders that can go into it, split) or None.

  split: from this index on the folders are merged manga themselves (shown in a separate group).
  """
  folders = list_subfolders(manga_root / author)
  choices = [folder for folder in folders if chapters_in_name(folder)]
  if not choices or len(folders) < 2:
    lines = ["You need a merged folder (name ending in 'Chapters 1-X')",
             "and a folder with the new chapter."]
    message_screen(author, lines, manga_root, title)
    return None

  folder = ask_single_folder(
      author, choices, title,
      "Enter the number of the already merged manga folder.", manga_root
  )
  if folder is None:
    return None

  manga = MangaPages(folder)
  if not manga.numbered and not allow_empty:
    message_screen(
        author, [f"{RED}No numbered pages in that folder.{RESET}"],
        manga_root, title,
    )
    return None

  others = [f for f in folders if f != folder]
  unmerged = [f for f in others if not chapters_in_name(f)]
  merged = [f for f in others if chapters_in_name(f)]
  return manga, unmerged + merged, len(unmerged)

def print_new_chapters(change):
  """List the new folders with the chapters, page counts and page ranges they get."""
  w = change.splice.digits
  page = change.splice.start
  chapter = change.first_chapter
  for folder in change.new_folders:
    amount, chapters = change.incoming.parts[folder.name]
    if not amount:
      print(f"  {CYAN}{folder.name}{RESET} {DIM}(no images, adds no chapter){RESET}")
      continue
    label = f"Chapter {chapter}" if chapters == 1 else f"Chapters {chapter}-{chapter + chapters - 1}"
    print(
        f"  {YELLOW}{label}{RESET}  {CYAN}{folder.name}{RESET}"
        f" {DIM}({amount} page{'' if amount == 1 else 's'}, pages {page:0{w}d}-{page + amount - 1:0{w}d}){RESET}"
    )
    page += amount
    chapter += chapters

def print_shift(change):
  """Say how the pages after the change move."""
  splice = change.splice
  w, delta = splice.digits, splice.delta
  tail = [number for number in change.manga.pages if number > splice.end]
  if tail and delta != 0:
    print(
        f"  {BOLD}Shift{RESET}   pages {min(tail):0{w}d}-{max(tail):0{w}d} become "
        f"{min(tail) + delta:0{w}d}-{max(tail) + delta:0{w}d} {DIM}({delta:+d}){RESET}"
    )
  elif not tail:
    print(f"  {DIM}No pages after it, nothing to shift.{RESET}")
  else:
    print(f"  {DIM}Same length, nothing to shift.{RESET}")

def print_totals(change):
  """Total page count and the 3-to-4 digit warning."""
  before = len(change.manga.numbered)
  print(f"\n  {before} pages -> {before + change.splice.delta} pages in total.")
  if change.splice.repad:
    print(
        f"\n  {YELLOW}The page count now needs {change.splice.digits} digits, so all "
        f"{before} existing pages are renamed to {change.splice.digits} digits.{RESET}"
    )

def print_folder_name(renamed_folder):
  if renamed_folder is not None:
    print(f"\n  {BOLD}New folder name{RESET}\n\n  {GREEN}{renamed_folder.name}{RESET}")
  else:
    print(f"\n  {YELLOW}The folder will not be renamed (no 'Chapters 1-N' ending, or the new name exists).{RESET}")

def confirm_change():
  """Ask 'Continue?'. Prints the cancel message and returns False on no."""
  if read_confirm("  Continue? (y/n) "):
    return True
  print("\n  Cancelled. Nothing was changed.\n")
  pause()
  return False

def apply_and_finish(change, done_text):
  """Run the change, check the result, then recycle and rename."""
  print()
  try:
    result = apply_change(
        change,
        progress=lambda n, t: print(f"\r  Copying pages... {n}/{t}", end="", flush=True),
    )
  except ChangeError as exc:
    print()
    label = {"splice": "\n  " + RED + "Failed: ", "count": "\n  " + RED + "Warning: ", "meta": "\n  " + RED}[exc.step]
    print(f"{label}{exc}{RESET}")
    print(f"  {exc.hint}\n")
    pause()
    return

  print("\n")
  if result.id_count:
    print(f"  {GREEN}OK{RESET}      meta.json updated {DIM}({result.id_count} gallery id{'' if result.id_count == 1 else 's'}){RESET}")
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
