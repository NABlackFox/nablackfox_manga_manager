"""Edit Merged Chapters > Add Missing Chapter: put folders in the middle, the chapters after them move up."""
from core.chapters.edit_merged import parse_insert, plan_insert
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import chapter_count
from terminal.author_menu.chapter_list import show_chapters
from terminal.author_menu.edit_merged.parts import (
    apply_and_finish, choose_merged_manga, print_folder_name, print_new_chapters, print_shift, print_totals,
)
from terminal.shared.prompts import ask_number, ask_several, confirm, show_message
from terminal.shared.ui import BOLD, GREEN, RESET, Screen


def run_add_missing_chapter(author, library):
  screen = Screen(library, "Add Missing Chapter", author)
  picked = choose_merged_manga(screen)
  if picked is None:
    return
  manga, folders, split = picked
  count = chapter_count(manga)

  hint = f"Enter the number the new chapter gets. Chapters from that number move up ({count + 1} = add at the end)."
  first = ask_number("  Chapter > ", lambda error: show_chapters(screen, manga, count, hint, error),
                     lambda text: parse_insert(manga, text))
  if first is None:
    return
  chosen = ask_several(screen, folders, verb="inserted", split=split,
                       note=f"Inserting into: {GREEN}{manga.folder.name}{RESET} starting as chapter {first}")
  if chosen is None:
    return
  try:
    change = plan_insert(manga, chosen, first)
  except NoPages as exc:
    show_message(screen, str(exc))
    return
  added = change.added

  screen.open()
  print(f"  {BOLD}In{RESET}  {GREEN}{manga.folder.name}{RESET}\n")
  print_new_chapters(change)
  print()
  if first <= count:
    print(f"  {BOLD}Chapters{RESET} {first}-{count} become {first + added}-{count + added}")
  print_shift(change)
  print_totals(change)
  print_folder_name(change)
  print(f"\n  After inserting, the {len(chosen)} new chapter folder(s) are moved to the recycle bin.\n")

  if confirm():
    chapters = f"chapter {first}" if added == 1 else f"chapters {first}-{first + added - 1}"
    apply_and_finish(change, f"{len(change.incoming.pages)} pages inserted as {chapters}.")
