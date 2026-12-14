"""Author menu > Edit chapter marker: change the page where a chapter starts. Repeats until Esc."""
from core.chapters.marker import check_start, plan_marker
from core.chapters.merged_folder import editable_chapter_count
from core.files import list_subfolders
from core.pages import MangaPages
from core.renames import rename_all
from terminal.author_menu.chapter_list import show_chapters
from terminal.shared.prompts import ask_number, ask_one, ask_steps, confirm, pause, show_message
from terminal.shared.ui import BOLD, CYAN, RED, RESET, Screen


def run_markers(author, library):
  screen = Screen(library, "Edit chapter marker", author)
  folders = [folder for folder in list_subfolders(library / author) if MangaPages(folder).numbered]
  if not folders:
    show_message(screen, "No folder with numbered pages (001.png, 002.png, ...) found.")
    return
  while True:
    folder = ask_one(screen, folders, "Enter the number of the manga folder.")
    if folder is None:
      return
    while _change_marker(screen, folder):
      pass                             # the next chapter of the same folder, until Esc


def _change_marker(screen, folder):
  """Ask for one marker and move it. False on Esc."""
  manga = MangaPages(folder)           # read again every time: the last change renamed pages
  answers = ask_steps(
      lambda: _ask_chapter(screen, manga),
      lambda chapter: _ask_start(screen, manga, chapter),
      lambda chapter, start: _ask_renames(screen, manga, chapter, start),
  )
  if answers is None:
    return False
  try:
    rename_all(answers[-1])
  except Exception as exc:
    print(f"\n  {RED}Failed: {exc}{RESET}")
    print("  Everything was rolled back.\n")
    pause()
  return True


def _ask_chapter(screen, manga):
  count = editable_chapter_count(manga)

  def parse(text):
    if not text.isdigit() or not 1 <= int(text) <= count:
      raise ValueError(f"Enter a chapter from 1 to {count}.")
    return int(text)

  hint = "Enter the chapter whose marker you want to change."
  return ask_number("  Chapter > ", lambda error: show_chapters(screen, manga, count, hint, error), parse)


def _ask_start(screen, manga, chapter):
  count = editable_chapter_count(manga)

  def parse(text):
    if not text.isdigit():
      raise ValueError("Enter a page number.")
    check_start(manga, chapter, int(text))
    return int(text)

  hint = f"Chapter {chapter}: enter the page number where it now starts."
  return ask_number("  Start page > ", lambda error: show_chapters(screen, manga, count, hint, error), parse)


def _ask_renames(screen, manga, chapter, start):
  """Show the new page names. Returns the renames on yes, None to choose another page."""
  renames = plan_marker(manga, chapter, start)
  if not renames:
    show_message(screen, f"Chapter {chapter} already starts at page {start}. Nothing to change.")
    return None
  print(f"\n  {BOLD}Chapter {chapter} will start at page {start}.{RESET}\n")
  for source, target in renames:
    print(f"  {source.name}  ->  {CYAN}{target.name}{RESET}")
  print()
  return renames if confirm() else None
