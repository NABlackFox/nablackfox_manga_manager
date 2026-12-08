from terminal.shared.utils import (
    BOLD, CYAN, DIM, GREEN, RED, YELLOW, RESET,
    clear_screen, print_header, print_title,
)
from terminal.shared.prompts import ask_merge_order, message_screen, read_confirm, pause
from terminal.author_menu.shared import merge_service

TITLE = "Merge manga"


def run_merge(author, manga_root):
  author_folder = manga_root / author
  from terminal.shared.utils import list_subfolders
  folders = list_subfolders(author_folder)
  if len(folders) < 2:
    message_screen(author, ["At least two manga folders are required to merge."], manga_root, TITLE)
    return

  chosen = ask_merge_order(author, folders, manga_root)
  if chosen is None:
    return

  try:
    preview = merge_service.preview(author_folder, [folder.name for folder in chosen])
  except merge_service.MergeError as error:
    message_screen(author, [f"{RED}{error}{RESET}"], manga_root, TITLE)
    return

  clear_screen()
  print_header(manga_root, f"Library: {manga_root}")
  print_title(TITLE, author)
  print(f"  {BOLD}Merge order{RESET}\n")
  digits = len(str(len(preview["order"])))
  for number, item in enumerate(preview["order"], start=1):
    count, chapters = item["pages"], item["chapters"]
    print(f"  {YELLOW}{number:>{digits}}.{RESET} {CYAN}{item['name']}{RESET} {DIM}({count} page{'' if count == 1 else 's'}, {chapters} chapter{'' if chapters == 1 else 's'}){RESET}")
  print(f"\n  {BOLD}Output folder{RESET}\n")
  print(f"  {GREEN}{preview['output_name']}{RESET}\n")
  print(f"  {preview['pages']} pages and {preview['chapters']} chapter(s) in total. After merging, the {len(preview['order'])} source folder(s)\n  are moved to the recycle bin.")
  if preview["existing_output"]:
    print(f"\n  {RED}The output folder already exists and is not empty. Files with the same names may be overwritten.{RESET}")
  print()

  if not read_confirm("  Continue? (y/n) "):
    print("\n  Cancelled. Nothing was changed.\n")
    pause()
    return

  try:
    result = merge_service.execute(author_folder, [item["name"] for item in preview["order"]])
  except merge_service.MergeError as error:
    print(f"\n  {RED}{error}{RESET}\n")
    pause()
    return

  print()
  if result["gallery_ids"]:
    print(f"  {GREEN}OK{RESET}      meta.json saved {DIM}({result['gallery_ids']} gallery id{'' if result['gallery_ids'] == 1 else 's'}){RESET}")
  for name in result["recycled"]:
    print(f"  {GREEN}OK{RESET}      {name}")
  for item in result["recycle_errors"]:
    print(f"  {RED}FAILED{RESET}  {item['name']} ({item['error']})")
  print(f"\n  {GREEN}Done!{RESET} {result['pages']} pages merged. The source folders are in the recycle bin\n  if you need them back.")
  print()
  pause()
