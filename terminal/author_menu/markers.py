"""Author menu > Edit chapter marker: change the page where a chapter starts. Repeats until Esc."""
from core.chapters.marker import check_start, marker_text, plan_marker
from core.chapters.marks import apply_marks
from core.chapters.merged_folder import editable_chapters
from core.chapters.number import parse_chapter
from core.files import list_subfolders
from core.pages import MangaPages
from terminal.author_menu.chapter_list import show_chapters
from terminal.shared.prompts import ask_number, ask_one, ask_steps, confirm, pause, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, RED, RESET, Screen, counted


def run_markers(author, library):
  screen = Screen(library, "Edit chapter marker", author)
  folders = [folder for folder in list_subfolders(library / author) if MangaPages(folder).numbered]
  if not folders:
    show_message(screen, "No folder with numbered pages (0001.png, 0002.png, ...) found.")
    return
  while True:
    folder = ask_one(screen, folders, "Enter the number of the manga folder.")
    if folder is None:
      return
    while _change_marker(screen, folder):
      pass                             # the next chapter of the same folder, until Esc


def _change_marker(screen, folder):
  """Ask for one marker and move it. False on Esc."""
  manga = MangaPages(folder)           # read again every time: the last change can have renamed pages
  answers = ask_steps(
      lambda: _ask_chapter(screen, manga),
      lambda chapter: _ask_start(screen, manga, chapter),
      lambda chapter, start: _ask_change(screen, manga, chapter, start),
  )
  if answers is None:
    return False
  try:
    apply_marks(manga, answers[-1])
  except Exception as exc:
    print(f"\n  {RED}Failed: {exc}{RESET}")
    print("  Everything was rolled back.\n")
    pause()
  return True


def _ask_chapter(screen, manga):
  chapters = editable_chapters(manga)
  hint = "Enter the chapter whose marker you want to change."
  return ask_number("  Chapter > ", lambda error: show_chapters(screen, manga, chapters, hint, error),
                    lambda text: parse_chapter(text, chapters))


def _ask_start(screen, manga, chapter):
  chapters = editable_chapters(manga)

  def parse(text):
    if not text.isdigit():
      raise ValueError("Enter a page number.")
    check_start(manga, chapter, int(text))
    return int(text)

  hint = f"Chapter {chapter}: enter the page number where it now starts."
  return ask_number("  Start page > ", lambda error: show_chapters(screen, manga, chapters, hint, error), parse)


def _ask_change(screen, manga, chapter, start):
  """Show what changes. Returns the new marks on yes, None to choose another page."""
  try:
    marks = plan_marker(manga, chapter, start)
  except ValueError as exc:            # two chapters on one page
    show_message(screen, str(exc))
    return None
  if marks is None:
    show_message(screen, f"Chapter {chapter} already starts at page {start}. Nothing to change.")
    return None
  print(f"\n  {BOLD}Chapter {chapter} will start at page {start}.{RESET}\n")
  print(f"  {CYAN}{marker_text(manga, chapter, start)}{RESET}")
  if old_names := len(manga.plain_renames()):
    print(f"\n  {DIM}The chapters move into meta.json. {counted(old_names, 'file name')} will lose the old -chapter ending.{RESET}")
  print()
  return marks if confirm() else None
