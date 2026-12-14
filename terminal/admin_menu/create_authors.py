"""The second half of Grab zip file: make author folders for the zips that match none, and move the zips there."""
from core.zips.author_match import find_author_folder, group_by_author
from core.zips.downloads import find_same_folder, folder_name_problem, move_zip
from terminal.admin_menu.move_zips import unzip_and_print
from terminal.shared.utils import DIM, GREEN, RED, RESET, YELLOW

LINE = "=" * 45


def create_missing_authors(waiting, library):
  """Ask about one author after the other.

  After every folder the zips that are left are matched again, so nothing that fits the new folder is asked about
  a second time.
  """
  if not waiting:
    return
  all_zips = waiting
  print(f"\n{YELLOW}{LINE}{RESET}")
  print(f"{YELLOW}CREATE MISSING AUTHOR FOLDERS{RESET}")
  print(f"{YELLOW}Found {len(group_by_author(waiting))} possible new author(s).{RESET}")
  print(f"{YELLOW}{LINE}{RESET}")

  created_count = moved_count = 0
  asked = set()
  while True:
    group = next(((names, zips) for names, zips in group_by_author(waiting) if zips[0] not in asked), None)
    if group is None:
      break
    names, zips = group
    asked.update(zips)

    answer = _ask_create(zips)
    if answer == "q":
      break
    folder, created = _ask_author_folder(names, library) if answer == "y" else (None, False)
    if folder is None:
      print(f"{DIM}Skipped.{RESET}")
      continue
    created_count += created

    # Match again: zips of other groups can fit the new folder too.
    fitting = [z for z in waiting if z in zips or find_author_folder(z.name, [folder])]
    moved_count += _move_and_unzip(fitting, folder)
    waiting = [z for z in waiting if z not in fitting]

  print(f"\n{GREEN}Author folders created: {created_count}{RESET}")
  print(f"{GREEN}Moved: {moved_count}{RESET}")
  print(f"{YELLOW}Not moved, still in download folder: {sum(z.exists() for z in all_zips)}{RESET}")


def _ask_create(zips):
  print(f"\n{DIM}{'-' * 45}{RESET}")
  print(f"{GREEN}ZIP files for this author: {len(zips)}{RESET}")
  for zip_file in zips:
    print(f"  {zip_file.name}")
  return input(
      f"\n{YELLOW}Create a folder for these ZIPs and move them there? [y/N, q = stop asking]: {RESET}"
  ).strip().casefold()


def _ask_author_folder(names, library):
  """Choose a name and make that folder, or use the one that exists. Returns (folder, created); (None, False) to skip."""
  while True:
    name = _ask_folder_name(names)
    if name is None:
      return None, False
    try:
      existing = find_same_folder(library, name)
      if existing is None:
        (library / name).mkdir()
        print(f"{GREEN}[CREATED] Folder: {name}{RESET}")
        return library / name, True
    except OSError as exc:
      print(f"{RED}[FAILED] Could not create folder: {exc}{RESET}")
      continue
    answer = input(f"{YELLOW}Folder already exists. Use the existing folder {existing.name}? [y/N]: {RESET}")
    if answer.strip().casefold() == "y":
      return existing, False


def _ask_folder_name(names):
  """A name from the file name, or one that is typed. None to skip."""
  if not names:
    print(f"{DIM}These file names do not say who the author is.{RESET}")
    return _ask_custom_name("Folder name (Enter to skip): ")

  print(f"\n{GREEN}Choose the folder name:{RESET}")
  for number, (letter, name) in enumerate(zip("AB", names), start=1):
    print(f"  {number}. Candidate {letter}: {name}")
  print("  3. Enter a custom folder name")
  print("  0. Skip")

  while True:
    choice = input("Your choice: ").strip()
    if choice == "0":
      return None
    if choice in ("1", "2") and int(choice) <= len(names):
      name = names[int(choice) - 1]
      problem = folder_name_problem(name)
      if not problem:
        return name
      print(f"{RED}{problem} Enter a custom name instead.{RESET}")
    elif choice == "3":
      name = _ask_custom_name("Enter custom folder name (Enter to go back): ")
      if name is not None:
        return name
    else:
      print(f"{RED}Invalid choice. Try again.{RESET}")


def _ask_custom_name(question):
  """Ask until the text can be a folder name. None on an empty line."""
  while True:
    name = input(question).strip()
    if not name:
      return None
    problem = folder_name_problem(name)
    if not problem:
      return name
    print(f"{RED}{problem}{RESET}")


def _move_and_unzip(zips, folder):
  moved = []
  for zip_file in zips:
    try:
      moved.append(move_zip(zip_file, folder))
      print(f"{GREEN}[MOVED] {zip_file.name} -> {folder.name}{RESET}")
    except OSError as exc:
      print(f"{RED}[FAILED] {zip_file.name}: {exc}{RESET}")
  unzip_and_print(moved)
  return len(moved)
