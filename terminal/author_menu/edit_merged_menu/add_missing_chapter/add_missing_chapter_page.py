from core.chapters.edit_merged import parse_insert, plan_insert
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import chapter_count
from terminal.shared.utils import BOLD, GREEN, RESET, clear_screen, print_header, print_title
from terminal.shared.prompts import ask_merge_order, ask_number, message_screen
from terminal.author_menu.shared.screens import (
    choose_merged_manga, show_chapters, print_new_chapters, print_shift,
    print_totals, print_folder_name, confirm_change, apply_and_finish
)

TITLE = "Add Missing Chapter"

def run_add_missing_chapter(author, manga_root):
  picked = choose_merged_manga(author, manga_root, TITLE)
  if picked is None:
    return
  manga, candidates, split = picked
  count = chapter_count(manga)

  first_chapter = ask_number(
      "  Chapter > ",
      lambda err: show_chapters(
          author, manga, count, manga_root, TITLE,
          f"Enter the number the new chapter gets. Chapters from that number move up "
          f"({count + 1} = add at the end).", err),
      lambda text: parse_insert(manga, text),
  )
  if first_chapter is None:
    return

  chosen = ask_merge_order(
      author, candidates, manga_root, title=TITLE, verb="inserted", split=split,
      note=f"Inserting into: {GREEN}{manga.folder.name}{RESET} starting as chapter {first_chapter}",
  )
  if chosen is None:
    return

  try:
    change = plan_insert(manga, chosen, first_chapter)
  except NoPages as exc:
    message_screen(author, [str(exc)], manga_root, TITLE)
    return
  added = change.added

  clear_screen()
  print_header(manga_root, f"Library: {manga_root}")
  print_title(TITLE, author)
  print(f"  {BOLD}In{RESET}  {GREEN}{manga.folder.name}{RESET}\n")
  print_new_chapters(change)
  print()
  if first_chapter <= count:
    print(f"  {BOLD}Chapters{RESET} {first_chapter}-{count} become {first_chapter + added}-{count + added}")
  print_shift(change)
  print_totals(change)
  print_folder_name(change.renamed_folder)
  print(f"\n  After inserting, the {len(chosen)} new chapter folder(s) are moved to the recycle bin.\n")

  if confirm_change():
    chapters = f"chapter {first_chapter}" if added == 1 else f"chapters {first_chapter}-{first_chapter + added - 1}"
    apply_and_finish(change, f"{len(change.incoming.pages)} pages inserted as {chapters}.")
