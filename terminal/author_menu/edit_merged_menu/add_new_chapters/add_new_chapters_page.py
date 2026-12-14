from core.chapters.edit_merged import plan_add
from core.chapters.incoming import NoPages
from terminal.shared.utils import BOLD, DIM, GREEN, RESET, clear_screen, print_header, print_title
from terminal.shared.prompts import ask_merge_order, message_screen
from terminal.author_menu.shared.screens import (
    choose_merged_manga, print_new_chapters, print_totals, print_folder_name,
    confirm_change, apply_and_finish
)

TITLE = "Add New Chapters"

def run_add_new_chapters(author, manga_root):
  picked = choose_merged_manga(author, manga_root, TITLE, allow_empty=True)
  if picked is None:
    return
  manga, candidates, split = picked

  chosen = ask_merge_order(
      author, candidates, manga_root, title=TITLE, verb="added", split=split,
      note=f"Adding to: {GREEN}{manga.folder.name}{RESET}",
  )
  if chosen is None:
    return

  try:
    change = plan_add(manga, chosen)
  except NoPages as exc:
    message_screen(author, [str(exc)], manga_root, TITLE)
    return

  clear_screen()
  print_header(manga_root, f"Library: {manga_root}")
  print_title(TITLE, author)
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
  print_folder_name(change.renamed_folder)
  print(f"\n  After adding, the {len(chosen)} new chapter folder(s) are moved to the recycle bin.\n")

  if confirm_change():
    apply_and_finish(change, f"{len(change.incoming.pages)} pages added. The new chapter folders are in the recycle bin.")
