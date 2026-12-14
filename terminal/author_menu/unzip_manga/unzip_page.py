from terminal.shared.utils import BOLD, DIM, GREEN, RED, RESET, clear_screen, print_header
from terminal.shared.prompts import read_confirm, pause
from core.zips.unzip import find_new_zips, unzip_all

def ask_continue(zips):
  print(f"  {BOLD}Ready to unzip{RESET}\n")
  for zip_file in zips:
    print(f"  {RED}{zip_file.name}{RESET}")
  print(f"\n  {DIM}Each zip is checked first (only page images and a valid meta.json are accepted), and deleted after it is unzipped successfully.{RESET}\n")
  return read_confirm("  Continue? (y/n) ")

def run_unzip(author, manga_root):
  clear_screen()
  print_header(manga_root, f"Library: {manga_root}")
  print(f"  {BOLD}Unzip manga{RESET} {DIM}-{RESET} {GREEN}{author}{RESET}\n")
  folder = manga_root / author
  to_unzip, skipped = find_new_zips(folder)

  print(
      f"  Found {BOLD}{len(to_unzip) + skipped}{RESET} zip(s):"
      f" {GREEN}{len(to_unzip)} new{RESET},"
      f" {DIM}{skipped} already unzipped{RESET}.\n"
  )

  if not to_unzip:
    print("  Nothing to unzip.")
  elif not ask_continue(to_unzip):
    print("\n  Cancelled. Nothing was changed.")
  else:
    print()
    failed = []
    for number, (zip_file, status, error) in enumerate(unzip_all(to_unzip), start=1):
      progress = f"[{number}/{len(to_unzip)}]"
      if status == "skipped":
        error = "a folder with this name already exists"
      if error is None:
        print(f"  {progress} {GREEN}OK{RESET}      {zip_file.name}")
      else:
        print(f"  {progress} {RED}FAILED{RESET}  {zip_file.name} ({error})")
        failed.append(zip_file.name)

    if failed:
      print(f"\n  {RED}Finished with {len(failed)} failure(s):{RESET}")
      for name in failed:
        print(f"    - {name}")
      print(f"  {DIM}The failed zips were kept untouched. Ones that failed the safety check were NOT unzipped: look at them before trying again.{RESET}")
    else:
      print(f"\n  {GREEN}Done!{RESET} {len(to_unzip)} zip(s) unzipped and deleted.")

  print()
  pause()