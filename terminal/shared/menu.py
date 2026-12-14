"""One menu for the whole program: a list of functions, chosen with one key.

To add a function to a menu, add one MenuItem to its list. The key is its place in the list (so at most 9).
"""
from collections import namedtuple

from terminal.shared.prompts import ESC, REFRESH, read_key
from terminal.shared.ui import DIM, GREEN, RESET, YELLOW

MenuItem = namedtuple("MenuItem", "name run description", defaults=("",))


def run_menu(items, show_top, hint, *arguments, refresh=False, still_there=lambda: True):
  """Show the menu again and again until Esc. A chosen function is called with `arguments`.

  show_top() draws what stands above the list. hint is added behind "Press 1-3 to choose, ".
  refresh: Ctrl+R draws the menu again. still_there: the menu closes when this is no longer true.
  """
  keys = {str(number): item for number, item in enumerate(items, start=1)}
  choices = {**keys, "escape": ESC}
  if refresh:
    choices["c-r"] = REFRESH

  message = ""
  while still_there():
    show_top()
    for key, item in keys.items():
      description = f"  {DIM}- {item.description}{RESET}" if item.description else ""
      print(f"  {YELLOW}{key}{RESET}  {item.name}{description}")
    print(f"\n  {DIM}Press 1-{len(items)} to choose, {hint}{RESET}\n")
    if message:
      print(f"  {GREEN}{message}{RESET}\n")

    choice = read_key(choices)
    if choice == ESC or not still_there():
      return
    if choice == REFRESH:
      message = "Refreshed."
    else:
      choice.run(*arguments)
      message = ""
