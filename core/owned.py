"""Which galleries are already here: in the library, or as a zip that waits to be unzipped."""
from core import gallery_meta
from core.files import list_subfolders
from core.zips.downloads import list_all_zips


class Owned:
  def __init__(self):
    self._known = {}                # manga folder -> (date and size of its meta.json, ids). Only a changed file is read again

  def in_library(self, root):
    """The ids of every manga, also of every chapter of a merged one."""
    known, found = {}, set()
    for author in list_subfolders(root):
      for folder in list_subfolders(author):
        try:
          stat = (folder / gallery_meta.META_NAME).stat()
          state = (stat.st_mtime_ns, stat.st_size)
        except OSError:
          state = None
        before = self._known.get(folder)
        ids = before[1] if before and before[0] == state else gallery_meta.ids_of(folder)
        known[folder] = (state, ids)
        found.update(ids)
    self._known = known
    return found

  @staticmethod
  def in_zips(root, zip_folders):
    """The ids in the names of the zips, in the download folders and in the author folders."""
    zips, _missing = list_all_zips([*zip_folders, *list_subfolders(root)])
    return {int(number) for file in zips for number in gallery_meta.FROM_NAME.findall(file.name)}
