"""Admin > Check chapter names: find folder names that do not fit their chapters, and rename them."""
from core.chapters.check_names import check_library, fix
from terminal.shared.prompts import pause, read_confirm
from terminal.shared.ui import BOLD, CYAN, DIM, GREEN, RED, RESET, YELLOW, Screen, counted


def check_names(library):
  Screen(library, "Check chapter names", "whole library").open()
  found = check_library(library)
  sure = [finding for finding in found if finding.new_name and finding.sure]
  unsure = [finding for finding in found if finding.new_name and not finding.sure]
  look = [finding for finding in found if not finding.new_name]
  if not found:
    print(f"  {GREEN}Every folder name fits its chapters.{RESET}\n")

  if look:
    print(f"  {BOLD}{YELLOW}Look at these yourself{RESET} {DIM}(Author menu > Edit chapter marker){RESET}\n")
    for finding in look:
      _print_finding(finding)
  _offer(sure, "These names do not count all chapters")
  _offer(unsure, "These names count more chapters than are marked. Say no if a marker is missing")
  pause()


def _print_finding(finding):
  print(f"  {finding.folder.parent.name} / {finding.folder.name}")
  if finding.new_name:
    print(f"    ->  {CYAN}{finding.new_name}{RESET}")
  print(f"    {DIM}{finding.why}{RESET}\n")


def _offer(findings, title):
  if not findings:
    return
  print(f"  {BOLD}{title}{RESET}\n")
  for finding in findings:
    _print_finding(finding)
  if not read_confirm(f"  Rename {counted(len(findings), 'folder')}? (y/n) "):
    print("\n  Nothing was renamed.\n")
    return
  errors = [(finding, fix(finding)) for finding in findings]
  failed = [(finding, error) for finding, error in errors if error is not None]
  print(f"\n  {GREEN}Renamed {counted(len(findings) - len(failed), 'folder')}.{RESET}")
  for finding, error in failed:
    print(f"  {RED}{finding.folder.name} could not be renamed: {error}{RESET}")
  print()
