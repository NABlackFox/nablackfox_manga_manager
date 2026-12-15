"""Edit Merged Chapters > Add New Chapters: put folders after the last page."""
from core.chapters.edit_merged import plan_add
from terminal.author_menu.edit_merged.parts import (
    apply_and_finish, ask_merged_manga, find_folders, print_folder_name, print_new_chapters, print_totals,
)
from terminal.shared.prompts import ask_several, ask_steps, confirm, show_message
from terminal.shared.ui import BOLD, DIM, GREEN, RESET, Screen


def run_add_new_chapters(author, library):
  screen = Screen(library, "Add New Chapters", author)
  found = find_folders(screen)
  if found is None:
    return
  answers = ask_steps(
      lambda: ask_merged_manga(screen, *found, allow_empty=True),
      lambda picked: ask_several(screen, picked.folders, verb="added", split=picked.split,
                                 note=f"Adding to: {GREEN}{picked.manga.folder.name}{RESET}"),
      lambda picked, chosen: _ask_change(screen, picked.manga, chosen),
  )
  if answers is not None:
    change = answers[-1]
    apply_and_finish(change, f"{len(change.incoming.pages)} pages added. The new chapter folders are in the recycle bin.")


def _ask_change(screen, manga, chosen):
  """Show what will happen. Returns the Change on yes, None to choose other folders."""
  try:
    change = plan_add(manga, chosen)
  except ValueError as exc:            # no pages, or two chapters on one page
    show_message(screen, str(exc))
    return None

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
  return change if confirm() else None
