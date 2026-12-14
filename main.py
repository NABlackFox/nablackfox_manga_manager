"""Starts the program: reads the arguments, then opens the reader or the manager."""
import sys

from config import MANGA_ROOT
from terminal.main_menu import ask_mode, run_manager
from terminal.read_mode import run_read_mode
from terminal.shared.ui import RED, RESET, YELLOW, clear_screen, enable_ansi

USAGE = """Manga library

Usage:
  python main.py            ask what to do (1 = read, 2 = manager)
  python main.py read       open the library in the browser straight away
  python main.py manage     open the manager straight away

Also accepted: -read  --read  -r   |   -manage  --manage  -manager  --manager  -m
On Windows you can type  py main.py read  instead of  python main.py read.
"""

# every spelling of an argument -> "read" or "manage"
ALIASES = {
    "read": "read", "r": "read",
    "manage": "manage", "manager": "manage", "m": "manage",
}

# the downloader used to be part of this program; it is a separate program now
MOVED = {"download", "downloader", "d"}


def parse_mode(args):
  """'read', 'manage' or None (ask). Exits with a short help text for -h or something unknown."""
  if not args:
    return None
  word = args[0].lstrip("-").casefold()
  if word in ("h", "help"):
    print(USAGE)
    sys.exit(0)
  if word in ALIASES and len(args) == 1:
    return ALIASES[word]
  if word in MOVED and len(args) == 1:
    print(f"{YELLOW}The downloader is a separate program now.{RESET} Run  python main.py  in the manga_downloader folder.\n")
    sys.exit(0)
  print(f"{RED}Unknown argument: {' '.join(args)}{RESET}\n")
  print(USAGE)
  sys.exit(2)


def main():
  forced = parse_mode(sys.argv[1:])
  enable_ansi()

  if not MANGA_ROOT.is_dir():
    print(f"{RED}Library folder not found: {MANGA_ROOT}{RESET}")
    print("Set MANGA_ROOT in the .env file (or create a 'manga' folder) and try again.")
    sys.exit(1)

  try:
    while True:
      mode = forced or ask_mode(MANGA_ROOT)
      if mode is None:
        break
      if mode == "read":
        run_read_mode(MANGA_ROOT)
      else:
        run_manager(MANGA_ROOT)
      if forced:       # started with an argument: stop when that part is done
        break
  except (KeyboardInterrupt, EOFError):
    pass

  clear_screen()
  print("Goodbye!")


if __name__ == "__main__":
  main()
