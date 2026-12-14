"""Edit Merged Chapters > Update Chapter: replace one chapter with another version of it."""
from core.chapters.edit_merged import parse_replace, plan_replace
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import chapter_count
from terminal.author_menu.chapter_list import show_chapters
from terminal.author_menu.edit_merged.parts import apply_and_finish, choose_merged_manga, print_shift, print_totals
from terminal.shared.prompts import ask_number, ask_one, confirm, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, Screen


def run_update_chapter(author, library):
  screen = Screen(library, "Update Chapter", author)
  picked = choose_merged_manga(screen)
  if picked is None:
    return
  manga, folders, split = picked

  hint = "Enter the chapter you want to replace."
  chapter = ask_number("  Chapter > ", lambda error: show_chapters(screen, manga, chapter_count(manga), hint, error),
                       lambda text: parse_replace(manga, text))
  if chapter is None:
    return
  new_folder = ask_one(screen, folders, f"Enter the number of the folder with the NEW chapter {chapter}.", split)
  if new_folder is None:
    return
  try:
    change = plan_replace(manga, new_folder, chapter)
  except NoPages:
    show_message(screen, f"{RED}No image files found in {new_folder.name}.{RESET}")
    return

  start, end, digits = change.splice.start, change.splice.end, change.splice.digits
  old_count, new_count = end - start + 1, len(change.incoming.pages)
  screen.open()
  print(f"  {BOLD}In{RESET}  {GREEN}{manga.folder.name}{RESET}\n")
  print(f"  {BOLD}Remove{RESET}  chapter {chapter}: pages {start:0{digits}d}-{end:0{digits}d} {DIM}({old_count} pages){RESET}")
  print(f"  {BOLD}Insert{RESET}  {CYAN}{new_folder.name}{RESET} {DIM}({new_count} pages){RESET}\n"
        f"           as pages {start:0{digits}d}-{start + new_count - 1:0{digits}d}")
  print_shift(change)
  print_totals(change)
  print(f"\n  Afterwards the replaced pages and the folder {new_folder.name}\n  are moved to the recycle bin.\n")

  if confirm():
    apply_and_finish(change, f"Chapter {chapter} replaced: {old_count} pages -> {new_count} pages.")
