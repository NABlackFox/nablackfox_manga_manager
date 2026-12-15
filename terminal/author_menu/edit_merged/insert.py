"""Edit Merged Chapters > Add Missing Chapter: put folders in the middle, the chapters after them move up."""
from core.chapters.edit_merged import parse_insert, plan_insert
from core.chapters.merged_folder import all_chapters, chapter_count
from terminal.author_menu.chapter_list import show_chapters
from terminal.author_menu.edit_merged.parts import (
    apply_and_finish, ask_merged_manga, find_folders, print_folder_name, print_new_chapters, print_shift, print_totals,
)
from terminal.shared.prompts import ask_number, ask_several, ask_steps, confirm, show_message
from terminal.shared.ui import BOLD, GREEN, RESET, Screen


def run_add_missing_chapter(author, library):
  screen = Screen(library, "Add Missing Chapter", author)
  found = find_folders(screen)
  if found is None:
    return
  answers = ask_steps(
      lambda: ask_merged_manga(screen, *found),
      lambda picked: _ask_number(screen, picked.manga),
      lambda picked, first: ask_several(
          screen, picked.folders, verb="inserted", split=picked.split,
          note=f"Inserting into: {GREEN}{picked.manga.folder.name}{RESET} starting as chapter {first}"),
      lambda picked, first, chosen: _ask_change(screen, picked.manga, first, chosen),
  )
  if answers is None:
    return
  _, first, _, change = answers
  chapters = f"chapter {first}" if change.added == 1 else f"chapters {first}-{first + change.added - 1}"
  apply_and_finish(change, f"{len(change.incoming.pages)} pages inserted as {chapters}.")


def _ask_number(screen, manga):
  count = chapter_count(manga)
  hint = f"Enter the number the new chapter gets. Chapters from that number move up ({count + 1} = add at the end)."
  return ask_number("  Chapter > ", lambda error: show_chapters(screen, manga, all_chapters(manga), hint, error),
                    lambda text: parse_insert(manga, text))


def _ask_change(screen, manga, first, chosen):
  """Show what will happen. Returns the Change on yes, None to choose other folders."""
  try:
    change = plan_insert(manga, chosen, first)
  except ValueError as exc:            # no pages, or two chapters on one page
    show_message(screen, str(exc))
    return None
  count, added = change.count, change.added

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
  return change if confirm() else None
