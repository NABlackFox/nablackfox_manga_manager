"""One time only: move the chapter markers of old manga from the file names (003-chapter2.webp) into their meta.json.

Can be deleted when the whole library is switched, together with terminal/admin_menu/switch_markers.py and its line in
terminal/admin_menu/admin_menu.py. Old manga can still be read without it.
"""
from core.chapters.marks import save
from core.files import list_subfolders
from core.pages import MangaPages
from core.renames import undo_on_failure


def find_old(library):
  """Every manga folder that still has markers in its file names, author by author. Changes nothing."""
  return [folder for author in list_subfolders(library) for folder in list_subfolders(author) if MangaPages(folder).plain_renames()]


def switch(folder):
  """Move the markers of one manga. Returns how many chapters it has. OSError or ValueError: nothing was changed.

  The chapters are saved before the first file is renamed, so they are never lost, even when the computer stops halfway.
  Doing it again then finishes the rest.
  """
  manga = MangaPages(folder)
  marks = manga.marks()
  with undo_on_failure() as log:
    save(folder, marks, log)
    for file, target in manga.plain_renames():
      log.move(file, target)
  return len(marks)
