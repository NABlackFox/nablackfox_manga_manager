"""The menu of one author: what is in the folder, and the functions for it."""
from core.files import natural_key
from terminal.author_menu.delete_pages import run_delete_pages
from terminal.author_menu.edit_merged.edit_merged_menu import run_edit_merged_menu
from terminal.author_menu.markers import run_markers
from terminal.author_menu.merge import run_merge
from terminal.author_menu.unzip import run_unzip
from terminal.shared.menu import MenuItem, run_menu
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, Screen

# Every function is called with (author, library)
ITEMS = [
    MenuItem("Unzip manga", run_unzip),
    MenuItem("Merge manga", run_merge),
    MenuItem("Edit Merged Chapters", run_edit_merged_menu),
    MenuItem("Edit chapter marker", run_markers),
    MenuItem("Delete pages", run_delete_pages),
]


def run_author_menu(author, library):
  folder = library / author

  def show_top():
    Screen(library).open()
    print(f"  {BOLD}Author:{RESET} {GREEN}{author}{RESET}\n")
    _print_contents(folder)
    print(f"  {BOLD}Functions{RESET}\n")

  run_menu(ITEMS, show_top, "Ctrl+R to refresh, Esc to go back, Ctrl+C to exit.", author, library,
           refresh=True, still_there=folder.is_dir)


def _print_contents(folder):
  try:
    entries = sorted((item for item in folder.iterdir() if not item.name.startswith(".")), key=natural_key)
  except OSError:
    entries = []
  folders = [item for item in entries if item.is_dir()]
  zips = [item for item in entries if item.is_file() and item.suffix.lower() == ".zip"]

  print(f"  {BOLD}Contents{RESET} {DIM}({len(folders)} folders, {len(zips)} zips){RESET}\n")
  if not entries:
    print(f"  {DIM}(empty){RESET}")
  for item in entries:
    if item in folders:
      print(f"  {CYAN}{item.name}/{RESET}")
    elif item in zips:
      print(f"  {RED}{item.name}{RESET}")
    else:
      print(f"  {item.name}")
  print()
