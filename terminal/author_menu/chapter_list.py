"""The list of chapters with the page where each one starts. Shown when a chapter number is asked."""
from terminal.shared.ui import DIM, GREEN, RED, RESET, YELLOW


def show_chapters(screen, manga, chapters, hint, error=""):
  """List these chapters of a manga (MangaPages), sub chapters (2.5) too."""
  screen.open()
  print(f"  {GREEN}{manga.folder.name}{RESET}\n")
  digits = max((len(str(chapter)) for chapter in chapters), default=1)
  for chapter in chapters:
    entries = manga.markers.get(chapter)
    if entries:
      number, file = entries[0]
      print(f"  {YELLOW}{chapter:>{digits}}{RESET}  starts at page {number}  {DIM}({file.name}){RESET}")
    else:
      print(f"  {YELLOW}{chapter:>{digits}}{RESET}  {DIM}no marker{RESET}")
  print(f"\n  {DIM}{hint}  Esc to go back.{RESET}\n")
  if error:
    print(f"  {RED}{error}{RESET}\n")
