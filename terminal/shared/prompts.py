"""Everything that asks the user something. Esc always means "no" or "go back" and gives None (or False)."""
import re

from prompt_toolkit import prompt
from prompt_toolkit.key_binding import KeyBindings

from terminal.shared.ui import BOLD, CYAN, DIM, RED, RESET, YELLOW

ESC, REFRESH = "esc", "refresh"


# ---------- keys and text ----------

def pause():
  input(f"  {DIM}Press Enter to go back...{RESET}")


def read_text(question, completer=None):
  """Ask for a line of text. None on Esc."""
  keys = KeyBindings()

  @keys.add("escape", eager=True)
  def _cancel(event):
    event.app.exit(result=None)

  return prompt(question, key_bindings=keys, completer=completer)


def read_key(choices, question="  > "):
  """Wait for one key press. choices: {key: what is returned}. Every other key does nothing."""
  keys = KeyBindings()

  @keys.add("<any>")
  def _ignore(event):
    pass

  for key, result in choices.items():
    @keys.add(key, eager=True)
    def _pick(event, result=result):
      event.app.exit(result=result)

  return prompt(question, key_bindings=keys)


def read_confirm(question):
  return read_key({"y": True, "Y": True, "n": False, "N": False, "escape": False}, question)


def confirm(question="  Continue? (y/n) ", cancelled="Nothing was changed."):
  """Ask before something is changed. On no, say that nothing happened and wait for Enter."""
  if read_confirm(question):
    return True
  print(f"\n  Cancelled. {cancelled}\n")
  pause()
  return False


def show_message(screen, *lines):
  """A screen with only a message."""
  screen.open()
  for line in lines:
    print(f"  {line}")
  print()
  pause()


def ask_number(question, show, parse):
  """Ask until parse(text) accepts the answer and return what it gives. None on Esc.

  show(error) draws the screen before every question; parse raises ValueError with a text for the user.
  """
  error = ""
  while True:
    show(error)
    text = read_text(question)
    if text is None:
      return None
    try:
      return parse(text.strip())
    except ValueError as exc:
      error = str(exc)


# ---------- choosing from a numbered list ----------

def parse_selection(text, count):
  """Turn '2', '1 3 5' or '4-7' into a list of numbers. ValueError when it does not fit a list of `count` items."""
  numbers = []
  for part in re.split(r"[,\s]+", text.strip()):
    if not part:
      continue
    match = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
    if not match:
      raise ValueError(f'"{part}" is not a number from the list.')
    start = int(match.group(1))
    end = int(match.group(2) or start)
    if start > end:
      raise ValueError(f'"{part}" is not a valid range.')
    if start < 1 or end > count:
      raise ValueError(f"{part} is out of range (the list has 1-{count}).")
    numbers.extend(range(start, end + 1))
  return numbers


def _print_list(items, split=None, chosen=()):
  """The numbered list. With `split`, the items from that index on are shown as a group of merged manga."""
  digits = len(str(len(items)))
  for index, item in enumerate(items):
    if split and index == 0:
      print(f"  {BOLD}Unmerged chapters{RESET}\n")
    if index == split:
      if split > 0:
        print()
      print(f"  {BOLD}{RED}Already merged folders (be careful, this combines two merged manga){RESET}\n")
    number = f"{index + 1:>{digits}}"
    if item in chosen:
      print(f"  {DIM}{number}  {item.name}{RESET}")
    else:
      color = RED if split is not None and index >= split else CYAN
      print(f"  {YELLOW}{number}{RESET}  {color}{item.name}{RESET}")


def ask_one(screen, items, question, split=None):
  """Let the user pick one item by its number. Items only need a `.name`. None on Esc."""

  def show(error):
    screen.open()
    _print_list(items, split)
    print(f"\n  {DIM}{question}  Esc to cancel.{RESET}\n")
    if error:
      print(f"  {RED}{error}{RESET}\n")

  def parse(text):
    numbers = parse_selection(text, len(items))
    if len(numbers) != 1:
      raise ValueError("Enter exactly one number.")
    return items[numbers[0] - 1]

  return ask_number("  Folder > ", show, parse)


def ask_several(screen, items, verb, noun="folder", label="Folder", chosen_label="Order so far", ordered=True, note="", split=None):
  """Let the user pick items one after the other, until Enter on an empty line. None on Esc.

  The texts: "Enter the number of each {noun} in the order it should be {verb}" and the question "{label} 1 >".
  """
  chosen, error = [], ""
  while True:
    _show_several(screen, items, chosen, error, verb, noun, chosen_label, ordered, note, split)
    error = ""
    text = read_text(f"  {label} {len(chosen) + 1} > ")
    if text is None:
      return None
    if not text.strip():
      if chosen:
        return chosen
      error = f"Pick at least one {noun} first."
      continue

    try:
      numbers = parse_selection(text, len(items))
    except ValueError as exc:
      error = str(exc)
      continue
    already = []
    for number in numbers:
      item = items[number - 1]
      if item in chosen:
        already.append(str(number))
      else:
        chosen.append(item)
    if already:
      error = f"Already added, skipped: {', '.join(already)}"


def _show_several(screen, items, chosen, error, verb, noun, chosen_label, ordered, note, split):
  screen.open()
  _print_list(items, split, chosen)
  print()
  if chosen:
    print(f"  {BOLD}{chosen_label}{RESET}\n")
    for item in chosen:
      print(f"  {item.name}")
    print()
  order = f" in the order it should be {verb}" if ordered else ""
  print(f"  {DIM}Enter the number of each {noun}{order} (e.g. 3, or 1 4 2, or 5-9).{RESET}")
  print(f"  {DIM}Press Enter on an empty line when you are done.  Esc to cancel.{RESET}\n")
  if note:
    print(f"  {note}\n")
  if error:
    print(f"  {RED}{error}{RESET}\n")
