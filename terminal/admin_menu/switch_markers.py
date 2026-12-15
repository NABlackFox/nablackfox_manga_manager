"""Admin > Move old chapter markers into meta.json. One time only, see core/chapters/switch_markers.py."""
from core.chapters.switch_markers import find_old, switch
from terminal.shared.prompts import confirm, pause
from terminal.shared.ui import BOLD, DIM, GREEN, RED, RESET, Screen, counted


def switch_markers(library):
  Screen(library, "Move old chapter markers into meta.json", "Admin").open()
  print(f"  {DIM}Looking through the library...{RESET}\n")
  folders = find_old(library)
  if not folders:
    print("  Nothing to switch. No manga has chapter markers in its file names.\n")
    pause()
    return

  print(f"  {BOLD}Manga with chapter markers in the file names{RESET} {DIM}({len(folders)}){RESET}\n")
  for folder in folders:
    print(f"  {_name(folder)}")
  print(f"\n  {DIM}The chapters move into meta.json and the files get plain names: 003-chapter2.webp becomes 003.webp.")
  print(f"  Make a backup of the library first if you have none.{RESET}\n")
  if confirm(f"  Switch {'this' if len(folders) == 1 else 'these'} {len(folders)} manga? (y/n) "):
    _switch_all(folders)
    pause()


def _switch_all(folders):
  print("\n")
  failed = 0
  for number, folder in enumerate(folders, start=1):
    try:
      print(f"  [{number}/{len(folders)}] {GREEN}OK{RESET}      {_name(folder)} {DIM}({counted(switch(folder), 'chapter')}){RESET}")
    except (OSError, ValueError) as exc:
      failed += 1
      print(f"  [{number}/{len(folders)}] {RED}SKIPPED{RESET} {_name(folder)}\n          {exc}")
  print(f"\n  {GREEN}Switched: {len(folders) - failed}{RESET}  {RED}Skipped: {failed}{RESET}")
  if failed:
    print(f"  {DIM}The skipped manga were not changed and still work as before. Fix the reason and run this again.{RESET}")
  print()


def _name(folder):
  return f"{folder.parent.name} / {folder.name}"
