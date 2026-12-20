"""Edit Merged Chapters > Update Chapter: replace one chapter with another version of it."""
from collections import namedtuple

from core.chapters.incoming import NoPages
from core.chapters.merged_folder import all_chapters, chapters_in_name
from core.chapters.replace_chapter import ChangeError, apply_change, parse_replace, plan_replace
from core.files import list_subfolders
from core.pages import MangaPages
from terminal.author_menu.chapter_list import show_chapters
from terminal.shared.prompts import ask_number, ask_one, ask_steps, confirm, pause, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, YELLOW, Screen, counted

# The chosen merged manga (MangaPages) and the folders that can hold the new version. From index `split` on the folders are
# merged manga themselves (shown in a separate group).
Picked = namedtuple("Picked", "manga folders split")


def run_update_chapter(author, library):
  screen = Screen(library, "Update Chapter", author)
  folders = list_subfolders(library / author)
  merged = [folder for folder in folders if chapters_in_name(folder)]
  if not merged or len(folders) < 2:
    show_message(screen, "You need a merged folder (name ending in 'Chapters 1-X')", "and a folder with the new chapter.")
    return
  answers = ask_steps(
      lambda: _ask_merged_manga(screen, folders, merged),
      lambda picked: _ask_chapter(screen, picked.manga),
      lambda picked, chapter: ask_one(screen, picked.folders, f"Enter the number of the folder with the NEW chapter {chapter}.",
                                      picked.split),
      lambda picked, chapter, new_folder: _ask_change(screen, picked.manga, chapter, new_folder),
  )
  if answers is not None:
    _apply(answers[-1])


def _ask_merged_manga(screen, folders, merged):
  """Let the user pick a merged manga. Returns a Picked, or None to go back."""
  while True:
    folder = ask_one(screen, merged, "Enter the number of the already merged manga folder.")
    if folder is None:
      return None
    manga = MangaPages(folder)
    if manga.numbered:
      break
    show_message(screen, f"{RED}No numbered pages in that folder.{RESET}")
  plain = [f for f in folders if f not in merged]
  return Picked(manga, plain + [f for f in merged if f != folder], len(plain))


def _ask_chapter(screen, manga):
  hint = "Enter the chapter you want to replace."
  return ask_number("  Chapter > ", lambda error: show_chapters(screen, manga, all_chapters(manga), hint, error),
                    lambda text: parse_replace(manga, text))


def _ask_change(screen, manga, chapter, new_folder):
  """Show what will happen. Returns the Change on yes, None to choose another folder."""
  try:
    change = plan_replace(manga, new_folder, chapter)
  except NoPages:
    show_message(screen, f"{RED}No image files found in {new_folder.name}.{RESET}")
    return None
  except ValueError as exc:            # two chapters on one page
    show_message(screen, str(exc))
    return None

  splice = change.splice
  start, end, digits = splice.start, splice.end, splice.digits
  old_count, new_count, total = end - start + 1, len(splice.placements), len(manga.numbered)
  screen.open()
  print(f"  {BOLD}In{RESET}  {GREEN}{manga.folder.name}{RESET}\n")
  print(f"  {BOLD}Remove{RESET}  chapter {chapter}: pages {start:0{digits}d}-{end:0{digits}d} {DIM}({old_count} pages){RESET}")
  print(f"  {BOLD}Insert{RESET}  {CYAN}{new_folder.name}{RESET} {DIM}({new_count} pages){RESET}\n"
        f"           as pages {start:0{digits}d}-{start + new_count - 1:0{digits}d}")
  _print_shift(change)
  print(f"\n  {total} pages -> {total + splice.delta} pages in total.")
  if splice.repad:
    print(f"\n  {YELLOW}Page names get {digits} digits, so every page is renamed.{RESET}")
  print(f"\n  Afterwards the replaced pages and the folder {new_folder.name}\n  are moved to the recycle bin.\n")
  return change if confirm() else None


def _print_shift(change):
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


def _apply(change):
  """Do the change and show what happened."""
  print()
  try:
    result = apply_change(change, progress=lambda done, total: print(f"\r  Copying pages... {done}/{total}", end="", flush=True))
  except ChangeError as exc:
    print(f"\n\n  {RED}Failed: {exc}{RESET}")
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
  print(f"\n  {GREEN}Done!{RESET} Chapter {change.chapter} replaced: {len(change.splice.removed)} pages -> {len(change.splice.placements)} pages.\n")
  pause()
