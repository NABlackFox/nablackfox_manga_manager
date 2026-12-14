"""The list of chapters with the page where each one starts. Shown when a chapter number is asked."""
from terminal.shared.ui import DIM, GREEN, RED, RESET, YELLOW


def show_chapters(screen, manga, count, hint, error=""):
  """List chapters 1 to count of a manga (MangaPages)."""
  screen.open()
  print(f"  {GREEN}{manga.folder.name}{RESET}\n")
  digits = len(str(count))
  for chapter in range(1, count + 1):
    entries = manga.markers.get(chapter)
    if entries:
      number, file = entries[0]
      print(f"  {YELLOW}{chapter:>{digits}}{RESET}  starts at page {number}  {DIM}({file.name}){RESET}")
    else:
      print(f"  {YELLOW}{chapter:>{digits}}{RESET}  {DIM}no marker{RESET}")
  print(f"\n  {DIM}{hint}  Esc to go back.{RESET}\n")
  if error:
    print(f"  {RED}{error}{RESET}\n")
