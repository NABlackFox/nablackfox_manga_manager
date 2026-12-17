"""Which galleries are already here: in the library, or as a zip that waits to be unzipped."""
from core import gallery_meta
from core.files import list_subfolders
from core.zips.downloads import list_downloaded_zips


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
  def in_zips(root, source_folder):
    """The ids in the names of the zips, in the download folder and in the author folders."""
    found = set()
    for folder in [source_folder, *list_subfolders(root)]:
      try:
        zips = list_downloaded_zips(folder)
      except OSError:
        continue
      for file in zips:
        found.update(int(number) for number in gallery_meta.FROM_NAME.findall(file.name))
    return found
