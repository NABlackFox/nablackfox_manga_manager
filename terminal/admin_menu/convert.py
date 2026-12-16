"""Admin > Convert images to WebP and fix page names: shows what core/webp/convert.py is doing."""
import shutil
from collections import Counter

from core.webp.convert import convert_library
from terminal.shared.prompts import confirm, pause
from terminal.shared.ui import DIM, GREEN, RED, RESET, YELLOW, Screen

BAR_WIDTH = 20             # width of the progress bar, in characters
COLORS = {"warn": YELLOW, "bad": RED}


class PrintedReport:
  """Prints every step of convert_library. The web has a report with the same methods in web/admin/convert.py."""

  def marker_removed(self, key):
    print(f"{YELLOW}[MARKER REMOVED] {key} (folder no longer exists){RESET}")

  def found(self, authors, folders, removed):
    if removed:
      print()
    print(f"Found {authors} author folder(s), {folders} chapter folder(s).\n")

  def author_image(self, name, count):
    print(f"{GREEN}[AUTHOR IMAGE] {name}: {count} converted{RESET}")

  def issue(self, kind, text):
    print(f"{COLORS[kind]}    {text}{RESET}")

  def marked(self, index, total, key):
    print(f"{DIM}[{index}/{total}] SKIP    {_fit(key)}  (already converted){RESET}")

  def progress(self, index, total, key, done, count):
    """Redraw one line:  [3/120] [########------------] 8/20  Author/Chapter"""
    if count == 0:
      line = f"[{index}/{total}] CHECKING  {key}"
    else:
      filled = BAR_WIDTH * done // count
      line = f"[{index}/{total}] [{'#' * filled}{'-' * (BAR_WIDTH - filled)}] {done}/{count}  {key}"
    print(f"\r\033[K{_fit(line)}", end="", flush=True)

  def folder_done(self, index, total, key, result):
    """Replace the progress line with a finished line."""
    if result.skipped or result.failed:
      color, text = YELLOW, (f"ISSUES  {key}: {result.converted} converted, {result.renamed} renamed, "
                             f"{result.skipped} skipped, {result.failed} failed")
    elif result.converted or result.renamed:
      color, text = GREEN, f"DONE    {key}: {result.converted} converted, {result.renamed} renamed"
    else:
      color, text = DIM, f"OK      {key}  (nothing to change)"
    print(f"\r\033[K{color}{_fit(f'[{index}/{total}] {text}')}{RESET}")

  def folder_stopped(self, key, result):
    """Ctrl+C in the middle of a folder. Replaces the progress line too."""
    print(f"\r\033[K{YELLOW}{_fit(f'STOPPED  {key}: {result.converted} converted so far')}{RESET}")

  def not_remembered(self, text):
    print(f"{RED}{text}{RESET}")


def _fit(text):
  """Cut a line so it never wraps (a wrapped line breaks the progress bar)."""
  width = shutil.get_terminal_size().columns - 1
  return text if len(text) <= width else text[: width - 3] + "..."


def convert_to_webp(library):
  Screen(library, "Convert images to WebP and fix page names", "Admin").open()
  print("  Goes through the whole library. Images that are not WebP are converted, and pages get")
  print("  the names 0001, 0002, ...")
  print("  The originals are deleted after each new file was checked. This can take long the first time.\n")
  if not confirm():
    return

  print(f"\n\nScanning manga library: {library}\n")
  totals = Counter()
  convert_library(library, PrintedReport(), totals)

  print("\n" + "=" * 50)
  print("WebP conversion + naming summary")
  print("=" * 50)
  print(f"{GREEN}Images converted:        {totals['converted']}{RESET}")
  print(f"{GREEN}Images renamed:          {totals['renamed']}{RESET}")
  print(f"{YELLOW}Images skipped:          {totals['skipped']}{RESET}")
  print(f"{RED}Images failed:           {totals['failed']}{RESET}")
  print(f"Folders changed:         {totals['folders_converted']}")
  print(f"Folders with issues:     {totals['folders_problem']}")
  print(f"{DIM}Folders nothing to do:   {totals['folders_clean']}{RESET}")
  print(f"{DIM}Folders already marked:  {totals['folders_marked']}{RESET}")
  print(f"{DIM}Markers removed:         {totals['markers_removed']}{RESET}")
  print()
  pause()
