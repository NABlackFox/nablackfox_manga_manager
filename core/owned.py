"""What is already here: galleries in the library, or in a zip that waits to be unzipped, and the authors that have a folder."""
from collections import namedtuple

from core import gallery_meta
from core.files import list_subfolders
from core.known_authors import KnownAuthors, makers_in
from core.zips.downloads import list_all_zips


# ids: of every manga, also of every chapter of a merged one. authors: KnownAuthors.
# newest: the highest id of every author folder with manga in it, 0 when none has an id. The site counts up, so a higher one is newer
Library = namedtuple("Library", "ids authors newest")


class Owned:
  def __init__(self):
    self._known = {}                # manga folder -> (date and size of its meta.json, ids, makers). Only a changed file is read again

  def library(self, root):
    known, ids, authors, newest = {}, set(), {}, {}
    for author in list_subfolders(root):
      makers = authors[author] = []
      for folder in list_subfolders(author):
        try:
          stat = (folder / gallery_meta.META_NAME).stat()
          state = (stat.st_mtime_ns, stat.st_size)
        except OSError:
          state = None
        entry = self._known.get(folder)
        if not entry or entry[0] != state:
          meta = gallery_meta.read(folder)
          entry = (state, gallery_meta.ids_of(folder, meta), makers_in(meta))
        known[folder] = entry
        ids.update(entry[1])
        makers.append(entry[2])
        newest[author.name] = max(newest.get(author.name, 0), *entry[1], 0)
    self._known = known
    return Library(ids, KnownAuthors(authors), newest)

  @staticmethod
  def in_zips(root, zip_folders):
    """The ids in the names of the zips, in the download folders and in the author folders."""
    zips, _missing = list_all_zips([*zip_folders, *list_subfolders(root)])
    return {int(number) for file in zips for number in gallery_meta.FROM_NAME.findall(file.name)}
