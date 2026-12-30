"""What the library and author pages show."""
import threading

from core.files import list_images, list_subfolders
from core.pages import MangaPages
from core.zips.unzip import find_new_zips
from web.library import meta as gallery_meta
from web.shared.requests import find_author, state_of

_scan_lock = threading.Lock()
_scan_cache = {}              # manga folder -> (state of its files, its pages)


def library(request):
  """Every author with the number of manga."""
  return [{
      "name": folder.name,
      "count": len(list_subfolders(folder)),
      "thumb": author_picture(folder) is not None,
  } for folder in sorted(list_subfolders(request.root), key=lambda f: f.name.casefold())]


def author(request):
  """Every manga of one author."""
  folder = find_author(request)
  if folder is None:
    raise LookupError
  manga = []
  for item in list_subfolders(folder):
    images = list_images(item)
    if images:
      manga.append({
          "name": item.name,
          "pages": len(images),
          "v": f"{item.stat().st_mtime_ns:x}",      # changes when the folder changes: keeps the cover fresh
          "meta": gallery_meta.brief(gallery_meta.read(item)),     # from meta.json; None for manga without one
      })
  return {"name": folder.name, "manga": manga, "zips": len(find_new_zips(folder)[0]), "thumb": author_picture(folder) is not None}


def author_picture(folder):
  """The picture that sits directly in an author folder, or None."""
  return next(iter(list_images(folder)), None)


def scan_pages(folder):
  """Every picture in reading order. Remembered until the folder changes."""
  state = state_of(folder)
  with _scan_lock:
    cached = _scan_cache.get(folder)
    if cached and cached[0] == state:
      return cached[1]

  pages = MangaPages(folder).images
  with _scan_lock:
    _scan_cache[folder] = (state, pages)
  return pages
