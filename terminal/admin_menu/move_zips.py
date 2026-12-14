"""Move zips into an author folder and unzip them, with one line on the screen for each."""
from core.zips.downloads import move_zip
from core.zips.unzip import unzip_all
from terminal.shared.ui import DIM, GREEN, RED, RESET, YELLOW


def move_and_print(zip_files, author_folder):
  """Returns the zips that were moved, at their new place."""
  moved = []
  for zip_file in zip_files:
    try:
      moved.append(move_zip(zip_file, author_folder))
      print(f"{GREEN}[MOVED] {zip_file.name} -> {author_folder.name}{RESET}")
    except OSError as exc:
      print(f"{RED}[FAILED] {zip_file.name}: {exc}{RESET}")
  return moved


def unzip_and_print(zip_files, indent=""):
  """Unzip the zips that were just moved. Other zips waiting in the author folder are not touched."""
  if not zip_files:
    return
  print(f"\n{indent}Unzipping...\n")
  done = failed = 0
  for zip_file, status, error in unzip_all(zip_files):
    if status == "ok":
      print(f"{indent}{GREEN}[UNZIPPED]{RESET} {zip_file.name}")
      done += 1
    elif status == "skipped":
      print(f"{indent}{YELLOW}[SKIPPED]{RESET} {zip_file.name} {DIM}(a folder with this name already exists){RESET}")
    else:
      print(f"{indent}{RED}[NOT UNZIPPED]{RESET} {zip_file.name} ({error})")
      failed += 1
  print(f"\n{indent}{GREEN}Unzipped: {done}{RESET}  {RED}Failed: {failed}{RESET}")
  if failed:
    print(f"{indent}{DIM}Failed zips stay in the author folder, untouched. Look at them before trying Unzip manga again.{RESET}")
