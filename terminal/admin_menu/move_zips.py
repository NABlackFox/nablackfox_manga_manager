"""Move zips into an author folder, with one line on the screen for each."""
from core.zips.downloads import move_zip
from terminal.shared.ui import DIM, GREEN, RED, RESET


def move_and_print(zip_files, author_folder):
  """Returns the zips that were moved, at their new place."""
  moved = []
  for zip_file in zip_files:
    try:
      moved.append(move_zip(zip_file, author_folder))
      print(f"{GREEN}[MOVED] {zip_file.name} -> {author_folder.name}{RESET}")
    except OSError as exc:
      print(f"{RED}[FAILED] {zip_file.name}: {exc}{RESET}")
  return moved


def print_unzip_hint(moved, indent=""):
  """moved: how many zips were moved."""
  if moved:
    print(f"\n{indent}{DIM}Not unzipped yet. Use Unzip manga in the author menu, or the Admin page in the browser.{RESET}")
