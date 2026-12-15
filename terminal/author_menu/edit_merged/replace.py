"""Edit Merged Chapters > Update Chapter: replace one chapter with another version of it."""
from core.chapters.edit_merged import parse_replace, plan_replace
from core.chapters.incoming import NoPages
from core.chapters.merged_folder import all_chapters
from terminal.author_menu.chapter_list import show_chapters
from terminal.author_menu.edit_merged.parts import apply_and_finish, ask_merged_manga, find_folders, print_shift, print_totals
from terminal.shared.prompts import ask_number, ask_one, ask_steps, confirm, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, Screen


def run_update_chapter(author, library):
  screen = Screen(library, "Update Chapter", author)
  found = find_folders(screen)
  if found is None:
    return
  answers = ask_steps(
      lambda: ask_merged_manga(screen, *found),
      lambda picked: _ask_chapter(screen, picked.manga),
      lambda picked, chapter: ask_one(screen, picked.folders, f"Enter the number of the folder with the NEW chapter {chapter}.",
                                      picked.split),
      lambda picked, chapter, new_folder: _ask_change(screen, picked.manga, chapter, new_folder),
  )
  if answers is None:
    return
  _, chapter, _, change = answers
  old_count = change.splice.end - change.splice.start + 1
  apply_and_finish(change, f"Chapter {chapter} replaced: {old_count} pages -> {len(change.incoming.pages)} pages.")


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
  return change if confirm() else None
