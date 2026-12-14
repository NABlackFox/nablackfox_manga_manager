"""Edit Merged Chapters > Add New Chapters: put folders after the last page."""
from core.chapters.edit_merged import plan_add
from core.chapters.incoming import NoPages
from terminal.author_menu.edit_merged.parts import (
    apply_and_finish, choose_merged_manga, print_folder_name, print_new_chapters, print_totals,
)
from terminal.shared.prompts import ask_several, confirm, show_message
from terminal.shared.ui import BOLD, DIM, GREEN, RESET, Screen


def run_add_new_chapters(author, library):
  screen = Screen(library, "Add New Chapters", author)
  picked = choose_merged_manga(screen, allow_empty=True)
  if picked is None:
    return
  manga, folders, split = picked

  chosen = ask_several(screen, folders, verb="added", split=split, note=f"Adding to: {GREEN}{manga.folder.name}{RESET}")
  if chosen is None:
    return
  try:
    change = plan_add(manga, chosen)
  except NoPages as exc:
    show_message(screen, str(exc))
    return

  screen.open()
  print(f"  {BOLD}Adding to{RESET}\n")
  print(f"  {GREEN}{manga.folder.name}{RESET}")
  if manga.numbered:
    print(f"  {DIM}({len(manga.numbered)} pages, last page {manga.last_page}){RESET}")
  else:
    print(f"  {DIM}(no numbered pages yet, starting from 1){RESET}")
  if manga.unnumbered:
    print(f"  {DIM}{manga.unnumbered} image(s) with non-numeric names are ignored.{RESET}")
  print(f"\n  {BOLD}Chapters to add{RESET}\n")
  print_new_chapters(change)
  print_totals(change)
  print_folder_name(change)
  print(f"\n  After adding, the {len(chosen)} new chapter folder(s) are moved to the recycle bin.\n")

  if confirm():
    apply_and_finish(change, f"{len(change.incoming.pages)} pages added. The new chapter folders are in the recycle bin.")
