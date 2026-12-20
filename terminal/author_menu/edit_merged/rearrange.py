"""Edit Merged Chapters > Re-arrange Chapters: the numbers stay, the pages move between them."""
from core.chapters.merged_folder import all_chapters
from core.chapters.rearrange import apply_rearrange, can_rearrange, parse_order, plan_rearrange, read_blocks
from core.files import list_subfolders
from core.pages import MangaPages
from terminal.author_menu.chapter_list import show_chapters
from terminal.shared.prompts import ask_number, ask_one, ask_steps, confirm, pause, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, Screen, counted


def run_rearrange(author, library):
  screen = Screen(library, "Re-arrange Chapters", author)
  folders = [folder for folder in list_subfolders(library / author) if can_rearrange(MangaPages(folder))]
  if not folders:
    show_message(screen, "No manga with at least two chapters found.")
    return
  answers = ask_steps(
      lambda: _ask_manga(screen, folders),
      lambda manga: _ask_order(screen, manga),
      lambda manga, plan: _ask_change(screen, plan),
  )
  if answers is None:
    return
  try:
    apply_rearrange(answers[1])
  except Exception as exc:
    print(f"\n  {RED}Failed: {exc}{RESET}")
    print("  Everything was rolled back.\n")
  else:
    print(f"\n  {GREEN}Done!{RESET} The chapters are in the new order.\n")
  pause()


def _ask_manga(screen, folders):
  """The chosen manga (MangaPages), or None to go back."""
  while True:
    folder = ask_one(screen, folders, "Enter the number of the manga folder.")
    if folder is None:
      return None
    manga = MangaPages(folder)
    try:
      read_blocks(manga)
      return manga
    except ValueError as exc:          # a chapter without a start page, for example
      show_message(screen, f"{RED}{exc}{RESET}")


def _ask_order(screen, manga):
  """The plan for the order that was typed, or None to go back."""
  hint = "Enter all chapters in the order they should be read (e.g. 2 1 3, or 5 1-4)."
  return ask_number("  New order > ", lambda error: show_chapters(screen, manga, all_chapters(manga), hint, error),
                    lambda text: plan_rearrange(manga, parse_order(manga, text)))


def _ask_change(screen, plan):
  """Show what changes. True on yes, None to type another order."""
  screen.open()
  print(f"  {BOLD}In{RESET}  {GREEN}{plan.manga.folder.name}{RESET}\n")
  for line in plan.lines:
    print(f"  {CYAN}{line}{RESET}")
  if old_names := len(plan.manga.plain_renames()):
    print(f"\n  {DIM}The chapters move into meta.json. {counted(old_names, 'file name')} will lose the old -chapter ending.{RESET}")
  print()
  return confirm() or None
