from terminal.shared.utils import (
    BOLD, CYAN, RED, RESET
)
from core.chapters import marker
from core.chapters.merged_folder import editable_chapter_count
from core.files import list_subfolders
from core.pages import MangaPages
from core.renames import rename_all
from terminal.shared.prompts import (
    ask_single_folder, ask_number, message_screen, read_confirm, pause
)
from terminal.author_menu.shared.screens import show_chapters

TITLE = "Edit chapter marker"

def run_markers(author, manga_root):
  folders = [f for f in list_subfolders(manga_root / author) if MangaPages(f).numbered]
  if not folders:
    message_screen(
        author, ["No folder with numbered pages (001.png, 002.png, ...) found."],
        manga_root, TITLE,
    )
    return

  folder = ask_single_folder(
      author, folders, TITLE,
      "Enter the number of the manga folder.", manga_root
  )
  if folder is None:
    return

  while True:
    manga = MangaPages(folder)
    count = editable_chapter_count(manga)

    def parse_chapter(text):
      if not text.isdigit() or not 1 <= int(text) <= count:
        raise ValueError(f"Enter a chapter from 1 to {count}.")
      return int(text)

    chapter = ask_number(
        "  Chapter > ",
        lambda err: show_chapters(
            author, manga, count, manga_root, TITLE,
            "Enter the chapter whose marker you want to change.", err),
        parse_chapter,
    )
    if chapter is None:
      return

    def parse_start(text):
      if not text.isdigit():
        raise ValueError("Enter a page number.")
      start = int(text)
      marker.check_start(manga, chapter, start)
      return start

    start = ask_number(
        "  Start page > ",
        lambda err: show_chapters(
            author, manga, count, manga_root, TITLE,
            f"Chapter {chapter}: enter the page number where it now starts.", err),
        parse_start,
    )
    if start is None:
      continue

    renames = marker.plan_marker(manga, chapter, start)
    if not renames:
      message_screen(
          author, [f"Chapter {chapter} already starts at page {start}. Nothing to change."],
          manga_root, TITLE,
      )
      continue

    print(f"\n  {BOLD}Chapter {chapter} will start at page {start}.{RESET}\n")
    for source, target in renames:
      print(f"  {source.name}  ->  {CYAN}{target.name}{RESET}")
    print()
    if not read_confirm("  Continue? (y/n) "):
      continue

    try:
      rename_all(renames)
    except Exception as exc:
      print(f"\n  {RED}Failed: {exc}{RESET}")
      print("  Everything was rolled back.\n")
      pause()
