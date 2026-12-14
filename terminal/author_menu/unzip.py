"""Author menu > Unzip manga."""
from core.zips.unzip import find_new_zips, unzip_all
from terminal.shared.prompts import confirm, pause
from terminal.shared.ui import BOLD, DIM, GREEN, RED, RESET, Screen


def run_unzip(author, library):
  Screen(library, "Unzip manga", author).open()
  zips, done_before = find_new_zips(library / author)
  print(f"  Found {BOLD}{len(zips) + done_before}{RESET} zip(s): {GREEN}{len(zips)} new{RESET}, "
        f"{DIM}{done_before} already unzipped{RESET}.\n")
  if not zips:
    print("  Nothing to unzip.\n")
    pause()
    return

  print(f"  {BOLD}Ready to unzip{RESET}\n")
  for zip_file in zips:
    print(f"  {RED}{zip_file.name}{RESET}")
  print(f"\n  {DIM}Each zip is checked first (only page images and a valid meta.json are accepted), and deleted after it is unzipped successfully.{RESET}\n")
  if confirm():
    _unzip(zips)
    pause()


def _unzip(zips):
  print()
  failed = []
  for number, (zip_file, status, error) in enumerate(unzip_all(zips), start=1):
    progress = f"[{number}/{len(zips)}]"
    if status == "ok":
      print(f"  {progress} {GREEN}OK{RESET}      {zip_file.name}")
    else:
      reason = error or "a folder with this name already exists"
      print(f"  {progress} {RED}FAILED{RESET}  {zip_file.name} ({reason})")
      failed.append(zip_file.name)

  if failed:
    print(f"\n  {RED}Finished with {len(failed)} failure(s):{RESET}")
    for name in failed:
      print(f"    - {name}")
    print(f"  {DIM}The failed zips were kept untouched. Ones that failed the safety check were NOT unzipped: look at them before trying again.{RESET}\n")
  else:
    print(f"\n  {GREEN}Done!{RESET} {len(zips)} zip(s) unzipped and deleted.\n")
