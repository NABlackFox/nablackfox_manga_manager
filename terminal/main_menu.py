"""The start menu (browser or manager) and the author list of the manager."""
from terminal.admin_menu.admin_menu import run_admin_menu
from terminal.author_menu.author_menu import run_author_menu
from terminal.author_picker import ask_author_name, find_author, list_authors, print_authors
from terminal.browser_mode import run_browser_mode
from terminal.shared.prompts import read_key
from terminal.shared.ui import BOLD, DIM, RED, RESET, YELLOW, Screen

# Words that open something else than an author
COMMANDS = {"admin": run_admin_menu, "web": run_browser_mode, "read": run_browser_mode}       # "read": the old name


def ask_mode(library):
  """Returns "web", "manage", or None to quit (Esc)."""
  Screen(library).open()
  print(f"  {BOLD}What do you want to do?{RESET}\n")
  print(f"  {YELLOW}1{RESET}  Browser   {DIM}search and manage manga in your browser{RESET}")
  print(f"  {YELLOW}2{RESET}  Manager   {DIM}unzip, merge and edit manga in this terminal{RESET}")
  print(f"\n  {DIM}Press 1 or 2. Esc or Ctrl+C to exit.{RESET}\n")
  return read_key({"1": "web", "2": "manage", "escape": None})


def run_manager(library):
  """The author list and everything behind it. Returns on Esc."""
  error = ""
  while True:
    authors = list_authors(library)
    if not authors:
      Screen(library).open()
      print(f"  {RED}No author folders found in the library.{RESET}\n")
      return

    _show_authors(authors, library, error)
    error = ""
    text = ask_author_name(authors)
    if text is None:
      return
    if not text:                       # Enter on an empty line: look again
      continue

    author = find_author(text, authors)
    if text.casefold() in COMMANDS:
      COMMANDS[text.casefold()](library)
    elif author:
      run_author_menu(author, library)
    else:
      error = f'No author folder named "{text}". Try again.'


def _show_authors(authors, library, error):
  Screen(library).open()
  print(f"  {BOLD}Authors{RESET} {DIM}({len(authors)}){RESET}\n")
  print_authors(authors, library)
  print()
  print(f"  {DIM}Type an author name (Tab to auto-complete).  Enter on an empty line to refresh.  Esc to go back, Ctrl+C to exit.{RESET}\n")
  if error:
    print(f"  {RED}{error}{RESET}\n")
