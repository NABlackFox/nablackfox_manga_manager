"""Author menu > Merge manga."""
from core.files import list_subfolders
from core.manga import merge
from terminal.shared.prompts import ask_several, confirm, pause, show_message
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, YELLOW, Screen, counted


def run_merge(author, library):
  screen = Screen(library, "Merge manga", author)
  folders = list_subfolders(library / author)
  if len(folders) < 2:
    show_message(screen, "At least two manga folders are required to merge.")
    return
  chosen = ask_several(screen, folders, verb="merged")
  if chosen is None:
    return

  names = [folder.name for folder in chosen]
  try:
    preview = merge.preview(library / author, names)
  except merge.MergeError as error:
    show_message(screen, f"{RED}{error}{RESET}")
    return
  screen.open()
  _print_preview(preview)
  if not confirm():
    return

  try:
    result = merge.execute(library / author, names)
  except merge.MergeError as error:
    print(f"\n  {RED}{error}{RESET}\n")
  else:
    _print_result(result)
  pause()


def _print_preview(preview):
  print(f"  {BOLD}Merge order{RESET}\n")
  digits = len(str(len(preview["order"])))
  for number, item in enumerate(preview["order"], start=1):
    print(f"  {YELLOW}{number:>{digits}}.{RESET} {CYAN}{item['name']}{RESET} "
          f"{DIM}({counted(item['pages'], 'page')}, {counted(item['chapters'], 'chapter')}){RESET}")
  print(f"\n  {BOLD}Output folder{RESET}\n")
  print(f"  {GREEN}{preview['output_name']}{RESET}\n")
  print(f"  {preview['pages']} pages and {preview['chapters']} chapter(s) in total. After merging, the {len(preview['order'])} source folder(s)\n"
        "  are moved to the recycle bin.\n")


def _print_result(result):
  print()
  if result["gallery_ids"]:
    print(f"  {GREEN}OK{RESET}      meta.json saved {DIM}({counted(result['gallery_ids'], 'gallery id')}){RESET}")
  for name in result["recycled"]:
    print(f"  {GREEN}OK{RESET}      {name}")
  for item in result["recycle_errors"]:
    print(f"  {RED}FAILED{RESET}  {item['name']} ({item['error']})")
  print(f"\n  {GREEN}Done!{RESET} {result['pages']} pages merged. The source folders are in the recycle bin\n  if you need them back.\n")
