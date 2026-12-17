"""Admin > Grab zip file (manual mode): pick the zips and the author yourself. Repeats until Esc."""
import config
from core.files import natural_key
from core.zips.downloads import describe_folders, list_all_zips, move_zip
from terminal.admin_menu.move_zips import print_unzip_hint
from terminal.author_picker import ask_author_name, find_author, list_authors, print_authors
from terminal.shared.prompts import ask_several, ask_steps, confirm, pause, show_message
from terminal.shared.ui import BOLD, DIM, GREEN, RED, RESET, Screen


def grab_by_hand(library):
  screen = Screen(library, "Grab zip (manual)", "Admin")
  while True:
    zips, missing = list_all_zips(config.ZIP_FOLDERS)
    if len(missing) == len(config.ZIP_FOLDERS):
      show_message(screen, f"{RED}Download folder does not exist or is not accessible:{RESET}", " and ".join(map(str, missing)))
      return
    zips.sort(key=natural_key)
    if not zips:
      show_message(screen, "No nhentai ZIP files left in the download folder.")
      return

    authors = list_authors(library)
    if not authors:
      show_message(screen, "No author folders found in the library.")
      return

    answers = ask_steps(
        lambda: ask_several(screen, zips, verb="moved", noun="ZIP", label="ZIP", ordered=False, chosen_label="ZIPs to move",
                            note=f"From: {GREEN}{describe_folders(config.ZIP_FOLDERS, missing)}{RESET}"),
        lambda chosen: _ask_author(screen, authors, chosen),
        lambda chosen, author: _ask_move(screen, chosen, library / author),
    )
    if answers is None:
      return
    chosen, author, _ = answers
    _move(chosen, library / author)


def _ask_author(screen, authors, chosen):
  error = ""
  while True:
    screen.open()
    print(f"  {BOLD}ZIPs to move{RESET} {DIM}({len(chosen)}){RESET}\n")
    for zip_file in chosen:
      print(f"  {zip_file.name}")
    print(f"\n  {BOLD}Authors{RESET} {DIM}({len(authors)}){RESET}\n")
    print_authors(authors, screen.library)
    print(f"\n  {DIM}Type the author name (Tab to auto-complete).  Esc to go back.{RESET}\n")
    if error:
      print(f"  {RED}{error}{RESET}\n")

    text = ask_author_name(authors)
    if text is None:
      return None
    author = find_author(text, authors)
    if author:
      return author
    error = f'No author folder named "{text}". Try again.'


def _ask_move(screen, zips, author_folder):
  """True on yes, None on no."""
  screen.open()
  print(f"  Move {len(zips)} ZIP(s) to {GREEN}{author_folder.name}{RESET}:\n")
  for zip_file in zips:
    note = f"  {RED}(already exists, will be skipped){RESET}" if (author_folder / zip_file.name).exists() else ""
    print(f"  {zip_file.name}{note}")
  print()
  return confirm() or None


def _move(zips, author_folder):
  moved = []
  print()
  for zip_file in zips:
    try:
      moved.append(move_zip(zip_file, author_folder))
      print(f"  {GREEN}[MOVED]{RESET} {zip_file.name}")
    except FileExistsError:
      print(f"  {RED}[FAILED]{RESET} {zip_file.name}: destination already exists")
    except OSError as exc:
      print(f"  {RED}[FAILED]{RESET} {zip_file.name}: {exc}")
  print(f"\n  {GREEN}Moved: {len(moved)}{RESET}  {RED}Failed: {len(zips) - len(moved)}{RESET}")
  print_unzip_hint(len(moved), indent="  ")
  print()
  pause()
