from core.chapters.edit_merged import parse_replace, plan_replace
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import chapter_count
from terminal.shared.utils import (
    BOLD, CYAN, DIM, GREEN, RED, RESET,
    clear_screen, print_header, print_title
)
from terminal.shared.prompts import ask_single_folder, ask_number, message_screen
from terminal.author_menu.shared.screens import (
    choose_merged_manga, show_chapters, print_shift, print_totals,
    confirm_change, apply_and_finish
)

TITLE = "Update Chapter"

def run_update_chapter(author, manga_root):
  picked = choose_merged_manga(author, manga_root, TITLE)
  if picked is None:
    return
  manga, candidates, split = picked

  chapter = ask_number(
      "  Chapter > ",
      lambda err: show_chapters(
          author, manga, chapter_count(manga), manga_root, TITLE,
          "Enter the chapter you want to replace.", err),
      lambda text: parse_replace(manga, text),
  )
  if chapter is None:
    return

  new_folder = ask_single_folder(
      author, candidates, TITLE,
      f"Enter the number of the folder with the NEW chapter {chapter}.", manga_root,
      split=split,
  )
  if new_folder is None:
    return

  try:
    change = plan_replace(manga, new_folder, chapter)
  except NoPages:
    message_screen(
        author, [f"{RED}No image files found in {new_folder.name}.{RESET}"],
        manga_root, TITLE,
    )
    return
  start, end, w = change.splice.start, change.splice.end, change.splice.digits
  old_count, new_count = end - start + 1, len(change.incoming.pages)

  clear_screen()
  print_header(manga_root, f"Library: {manga_root}")
  print_title(TITLE, author)
  print(f"  {BOLD}In{RESET}  {GREEN}{manga.folder.name}{RESET}\n")
  print(f"  {BOLD}Remove{RESET}  chapter {chapter}: pages {start:0{w}d}-{end:0{w}d} {DIM}({old_count} pages){RESET}")
  print(
      f"  {BOLD}Insert{RESET}  {CYAN}{new_folder.name}{RESET} {DIM}({new_count} pages){RESET}"
      f"\n           as pages {start:0{w}d}-{start + new_count - 1:0{w}d}"
  )
  print_shift(change)
  print_totals(change)
  print(
      f"\n  Afterwards the replaced pages and the folder {new_folder.name}\n"
      f"  are moved to the recycle bin.\n"
  )

  if confirm_change():
    apply_and_finish(change, f"Chapter {chapter} replaced: {old_count} pages -> {new_count} pages.")
