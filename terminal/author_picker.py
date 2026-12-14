"""The list of authors, and choosing one by typing the name."""
import shutil
import unicodedata

from prompt_toolkit.completion import WordCompleter

from core.files import list_subfolders
from terminal.shared.prompts import read_text
from terminal.shared.ui import BOLD, CYAN, DIM, RESET, YELLOW


def list_authors(library):
  """The names of all author folders, in alphabetical order."""
  return sorted((folder.name for folder in list_subfolders(library)), key=str.casefold)


def ask_author_name(names):
  """Type a name, Tab completes it. None on Esc."""
  completer = WordCompleter(names, ignore_case=True, match_middle=True, sentence=True)
  text = read_text("  Author > ", completer)
  return None if text is None else text.strip().strip("\"'")


def find_author(text, names):
  """The author with this name (capitals do not count), or None."""
  return next((name for name in names if name.casefold() == text.casefold()), None)


def print_authors(names, library):
  """All authors in columns under their first letter, each with the number of manga."""
  entries = [(name, len(list_subfolders(library / name))) for name in names]
  width = shutil.get_terminal_size().columns - 4
  column = min(max(len(f"{name} ({count})") for name, count in entries) + 3, width)

  groups = {}
  for entry in entries:
    groups.setdefault(_letter(entry[0]), []).append(entry)
  for letter in sorted(groups, key=lambda key: (key != "#", key)):
    print(f"  {BOLD}{CYAN}{letter}{RESET}")
    _print_rows(groups[letter], max(1, width // column), column)
    print()


def _letter(name):
  """The heading for an author: A-Z, or # for numbers and symbols (the web has the same rule in common.js)."""
  first = unicodedata.normalize("NFD", name[:1])[:1]
  return first.upper() if first.isalpha() else "#"


def _print_rows(entries, columns, width):
  """Left to right, then the next line. A name that is too long is cut."""
  for start in range(0, len(entries), columns):
    line = "    "
    for name, count in entries[start:start + columns]:
      if len(f"{name} ({count})") > width - 1:
        name = name[: width - 6 - len(str(count))] + "..."
      padding = " " * (width - len(f"{name} ({count})"))
      line += f"{YELLOW}{name}{RESET} {DIM}({count}){RESET}{padding}"
    print(line.rstrip())
