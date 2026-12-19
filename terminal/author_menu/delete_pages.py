"""Author menu > Delete pages."""
from collections import namedtuple

from core.chapters.merged_folder import chapters_in_name
from core.files import list_subfolders
from core.manga.delete_pages import STAGING_NAME, delete_and_renumber
from core.pages import MangaPages
from terminal.shared.prompts import ask_one, ask_several, ask_steps, confirm, pause, show_message
from terminal.shared.ui import BOLD, DIM, GREEN, RED, RESET, YELLOW, Screen

PageRow = namedtuple("PageRow", "number name")       # one line of the list: .name is what is shown


def run_delete_pages(author, library):
  screen = Screen(library, "Delete pages", author)
  folders = [folder for folder in list_subfolders(library / author) if MangaPages(folder).numbered]
  if not folders:
    show_message(screen, "No folders with numbered page images were found.")
    return
  answers = ask_steps(
      lambda: ask_one(screen, folders, "Choose the manga folder to delete pages from."),
      lambda folder: _ask_pages(screen, folder),
      lambda folder, selected: _warn_three_times(folder, selected) or None,
  )
  if answers is None:
    return
  folder, selected, _ = answers

  try:
    deleted, remaining, recycle_error = delete_and_renumber(folder, selected)
  except Exception as exc:
    print(f"\n  {RED}Deletion/renumbering failed: {exc}{RESET}")
    print("  The operation attempted to put everything back. Check the folder before retrying.\n")
  else:
    _print_result(folder, selected, deleted, remaining, recycle_error)
  pause()


def _ask_pages(screen, folder):
  """The chosen page numbers in order. None on Esc."""
  rows = _page_rows(MangaPages(folder))
  if not rows:
    show_message(screen, "No numbered page images remain in this folder.")
    return None
  picked = ask_several(screen, rows, verb="deleted", noun="page", label="Page", ordered=False, chosen_label="Pages to delete",
                       note=f"Deleting from: {GREEN}{folder.name}{RESET}")
  return None if picked is None else sorted(row.number for row in picked)


def _page_rows(manga):
  rows = []
  for number, files in sorted(manga.pages.items()):
    name = f"Page {number}: {', '.join(file.name for file in files)}"
    marker = next((manga.chapter_of(file) for file in files if manga.chapter_of(file) is not None), None)
    if marker is not None:
      name += f"  [chapter {marker} marker]"
    rows.append(PageRow(number, name))
  return rows


def _warn_three_times(folder, selected):
  """True when the user said yes three times."""
  warnings = (
      ("WARNING 1/3: PAGE DELETION", "  Confirm deletion? (y/n) ",
       f"Selected page numbers: {', '.join(map(str, selected))}",
       "These image files will be moved to the recycle bin."),
      ("WARNING 2/3: RENUMBERING", "  Are you absolutely sure? (y/n) ",
       f"Folder: {folder.name}",
       "All remaining numbered pages will be renumbered from 0001.",
       "Chapter markers may move to the first surviving page of their chapter."),
      ("WARNING 3/3: FINAL CONFIRMATION", "  Delete these pages now? (y/n) ",
       "This changes filenames and sends selected pages to the recycle bin.",
       "Review your selection before continuing."),
  )
  for title, question, *lines in warnings:
    print(f"\n  {RED}{BOLD}{title}{RESET}")
    print("\n".join(f"  {RED}{line}{RESET}" for line in lines) + "\n")
    if not confirm(question):
      return False
  return True


def _print_result(folder, selected, deleted, remaining, recycle_error):
  print(f"\n  {GREEN}Done! Removed {deleted} image file(s) across {len(selected)} selected page number(s).{RESET}")
  print(f"  {GREEN}{remaining} numbered page image(s) remain; numbering has been compacted.{RESET}")
  if recycle_error:
    print(f"  {RED}The selected pages could not be sent to the recycle bin: {recycle_error}{RESET}")
    print(f"  {RED}They are still in the hidden folder: {folder / STAGING_NAME}{RESET}")
  if chapters_in_name(folder):
    print(f"  {DIM}This is a merged folder. Chapter markers were kept on the first surviving page of each chapter where possible.{RESET}")
    print(f"  {YELLOW}If an entire chapter was deleted, review the folder's Chapters 1-X name and markers afterward.{RESET}")
  print()
