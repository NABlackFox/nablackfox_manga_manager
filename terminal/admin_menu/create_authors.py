"""The second half of Grab zip file: make author folders for the zips that match none, and move the zips there."""
from core.zips.author_match import find_author_folder, group_by_author
from core.zips.downloads import find_same_folder, folder_name_problem
from terminal.admin_menu.move_zips import move_and_print, unzip_and_print
from terminal.shared.prompts import confirm, read_key, read_text
from terminal.shared.ui import DIM, GREEN, RED, RESET, YELLOW

LINE = "=" * 45
STOP = "stop"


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

    answer = _ask_author(names, zips, library)
    if answer == STOP:
      break
    if answer is None:
      print(f"{DIM}Skipped.{RESET}")
      continue
    folder, created = answer
    created_count += created

    # Match again: zips of other groups can fit the new folder too.
    fitting = [z for z in waiting if z in zips or find_author_folder(z.name, [folder])]
    moved = move_and_print(fitting, folder)
    unzip_and_print(moved)
    moved_count += len(moved)
    waiting = [z for z in waiting if z not in fitting]

  print(f"\n{GREEN}Author folders created: {created_count}{RESET}")
  print(f"{GREEN}Moved: {moved_count}{RESET}")
  print(f"{YELLOW}Not moved, still in download folder: {sum(z.exists() for z in all_zips)}{RESET}")


def _ask_author(names, zips, library):
  """Returns (folder, created), None to skip these zips, or STOP."""
  while True:
    print(f"\n{DIM}{'-' * 45}{RESET}")
    print(f"{GREEN}ZIP files for this author: {len(zips)}{RESET}")
    for zip_file in zips:
      print(f"  {zip_file.name}")
    print(f"\n{DIM}y = yes, n = skip these ZIPs, Esc = stop asking{RESET}")
    answer = read_key({"y": True, "Y": True, "n": None, "N": None, "escape": STOP},
                      f"{YELLOW}Create a folder for these ZIPs and move them there? (y/n) {RESET}")
    if answer is not True:
      return answer
    found = _ask_author_folder(names, library)
    if found is not None:              # Esc: ask about these zips again
      return found


def _ask_author_folder(names, library):
  """Choose a name and make that folder, or use the one that exists. Returns (folder, created), or None on Esc."""
  while True:
    name = _ask_folder_name(names)
    if name is None:
      return None
    try:
      existing = find_same_folder(library, name)
      if existing is None:
        (library / name).mkdir()
        print(f"{GREEN}[CREATED] Folder: {name}{RESET}")
        return library / name, True
    except OSError as exc:
      print(f"{RED}[FAILED] Could not create folder: {exc}{RESET}")
      continue
    if confirm(f"{YELLOW}Folder already exists. Use the existing folder {existing.name}? (y/n) {RESET}"):
      return existing, False


def _ask_folder_name(names):
  """A name from the file name, or one that is typed. None on Esc."""
  if not names:
    print(f"\n{DIM}These file names do not say who the author is.{RESET}")
    return _ask_custom_name()

  choices = {str(number): name for number, name in enumerate(names, start=1)}
  while True:
    print(f"\n{GREEN}Choose the folder name:{RESET}")
    for number, name in choices.items():
      print(f"  {number}. Candidate {'AB'[int(number) - 1]}: {name}")
    print("  3. Enter a custom folder name")
    print(f"{DIM}Press a number. Esc to go back.{RESET}")

    name = read_key({**choices, "3": "", "escape": None}, "Your choice: ")
    if name is None:
      return None
    if name:
      problem = folder_name_problem(name)
      if not problem:
        return name
      print(f"{RED}{problem} Enter a custom name instead.{RESET}")
    else:
      name = _ask_custom_name()
      if name is not None:             # Esc: show the choices again
        return name


def _ask_custom_name():
  """Ask until the text can be a folder name. None on Esc."""
  while True:
    name = read_text("Folder name (Esc to go back): ")
    if name is None:
      return None
    problem = folder_name_problem(name.strip())
    if not problem:
      return name.strip()
    print(f"{RED}{problem}{RESET}")
