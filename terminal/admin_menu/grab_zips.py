"""Admin > Grab zip file: find the author of every downloaded zip, show the plan, then move the zips."""
from collections import defaultdict

from config import ZIP_SOURCE_FOLDER
from core.files import list_subfolders
from core.zips.author_match import find_author_folder
from core.zips.downloads import list_downloaded_zips
from terminal.admin_menu.create_authors import create_missing_authors
from terminal.admin_menu.move_zips import move_and_print, print_unzip_hint
from terminal.shared.prompts import confirm, pause
from terminal.shared.ui import DIM, GREEN, RED, RESET, YELLOW


def grab_zips(library):
  zips = _find_zips(library)
  if zips:
    # Show the complete plan before anything is moved.
    matched, no_author, already_there = _match(zips, list_subfolders(library))
    total, moved = sum(map(len, matched.values())), 0
    _print_plan(zips, matched, no_author, already_there, total)
    if total:
      if not confirm(f"\nMove these {total} ZIP file(s) to their author folders? (y/n) "):
        return
      moved = _move(matched, left=len(no_author) + len(already_there))
    else:
      print(f"\n{YELLOW}Nothing can be moved safely.{RESET}")
    moved += create_missing_authors(no_author, library)
    print_unzip_hint(moved)
  print()
  pause()


def _find_zips(library):
  """The downloaded zips. Says why when there are none."""
  if not ZIP_SOURCE_FOLDER.is_dir():
    print(f"{RED}Download folder does not exist or is not accessible:\n{ZIP_SOURCE_FOLDER}{RESET}")
    return []
  if not library.is_dir():
    print(f"{RED}Manga library folder does not exist or is not accessible:\n{library}{RESET}")
    return []
  try:
    zips = sorted(list_downloaded_zips(ZIP_SOURCE_FOLDER), key=lambda file: file.name.casefold())
  except OSError as exc:
    print(f"{RED}Cannot scan a folder: {exc}{RESET}")
    return []
  if not zips:
    print(f"Download folder: {ZIP_SOURCE_FOLDER}\n\n{DIM}No matching ZIP files were found.{RESET}")
  return zips


def _match(zips, authors):
  """({author folder: [zips]}, zips without an author folder, zips whose author already has a zip with that name)."""
  matched, no_author, already_there = defaultdict(list), [], []
  for zip_file in zips:
    author = find_author_folder(zip_file.name, authors)
    if author is None:
      no_author.append(zip_file)
    elif (author / zip_file.name).exists():
      already_there.append(zip_file)
    else:
      matched[author].append(zip_file)
  return matched, no_author, already_there


def _print_plan(zips, matched, no_author, already_there, total):
  print(f"\n{GREEN}ZIP files found: {len(zips)}{RESET}")
  print(f"Download folder: {ZIP_SOURCE_FOLDER}\n")
  for author in sorted(matched, key=lambda folder: folder.name.casefold()):
    print(f"{GREEN}{author.name}:{RESET}")
    for zip_file in matched[author]:
      print(f"  {zip_file.name}")
    print()

  print(f"{YELLOW}None Match:{RESET}")
  for zip_file in zips:
    if zip_file in no_author:
      print(f"  {zip_file.name} (no matching author)")
    elif zip_file in already_there:
      print(f"  {zip_file.name} (destination file already exists)")
  if not no_author and not already_there:
    print("  None")
  print(f"\nMatched ZIP files: {total}")
  print(f"Unmatched / conflicts: {len(no_author) + len(already_there)}")


def _move(matched, left):
  """Returns how many zips were moved."""
  print("\nMoving files...\n")
  moved = []
  for author, zips in matched.items():
    moved += move_and_print(zips, author)
  failed = sum(map(len, matched.values())) - len(moved)

  print("\n" + "=" * 45)
  print("ZIP grabbing summary")
  print("=" * 45)
  print(f"{GREEN}Moved: {len(moved)}{RESET}")
  print(f"{RED}Failed: {failed}{RESET}")
  print(f"{YELLOW}Left in download folder: {left + failed}{RESET}")
  return len(moved)
