"""How the terminal looks: colors, and the banner at the top of every screen."""
import ctypes
import os
import shutil

# Terminal colors (ANSI)
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
YELLOW = "\033[33m"
RED = "\033[31m"
GREEN = "\033[32m"


def enable_ansi():
  """Turn on colors in the Windows console."""
  if os.name != "nt":
    return
  try:
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.GetStdHandle(-11)  # standard output
    mode = ctypes.c_ulong()
    if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
      kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # VT processing
  except Exception:
    pass


def clear_screen():
  """Clear the terminal and its scroll-back."""
  print("\033[2J\033[3J\033[H", end="", flush=True)


class Screen:
  """What stands at the top of a screen. open() clears the terminal and prints it.

    Screen(library).open()                        only the banner
    Screen(library, "Merge manga", "Alpha")       the banner, then "Merge manga - Alpha"
  """

  def __init__(self, library, title="", author=""):
    self.library, self.title, self.author = library, title, author

  def open(self):
    clear_screen()
    line = "=" * min(shutil.get_terminal_size().columns, 80)
    print(f"{CYAN}{line}{RESET}")
    print(f"{BOLD}{CYAN}  MANGA LIBRARY MANAGER{RESET}")
    print(f"{DIM}  Library: {self.library}{RESET}")
    print(f"{CYAN}{line}{RESET}\n")
    if self.title:
      print(f"  {BOLD}{self.title}{RESET} {DIM}-{RESET} {GREEN}{self.author}{RESET}\n")


def chapter_text(chapters, subs):
  """"4 chapters", "4 chapters, 2 sub chapters"."""
  return counted(chapters, "chapter") + (f", {counted(subs, 'sub chapter')}" if subs else "")


def counted(number, word):
  """"1 page", "2 pages"."""
  return f"{number} {word}{'' if number == 1 else 's'}"
