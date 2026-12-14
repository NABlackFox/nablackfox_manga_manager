"""What the library, author and manga pages (and the reader) show."""
import threading

from core.files import list_images, list_subfolders
from core.pages import parse_page
from core.zips.unzip import find_new_zips
from web.library import meta as gallery_meta
from web.shared.requests import find_author, find_manga, version_of

try:
  from PIL import Image
except ImportError:
  Image = None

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
  return {"name": folder.name, "manga": manga, "zips": len(find_new_zips(folder)[0])}


def manga(request):
  """One manga with all its pages."""
  folder = find_manga(request)
  if folder is None:
    raise LookupError
  return {
      "author": request.query.get("a"),
      "title": folder.name,
      "version": version_of(folder),
      "meta": gallery_meta.read(folder),            # the full gallery information, or None
      "pages": [{"chapter": page["chapter"], "w": page["w"], "h": page["h"]} for page in scan_pages(folder)],
  }


def author_picture(folder):
  """The picture that sits directly in an author folder, or None."""
  return next(iter(list_images(folder)), None)


def scan_pages(folder):
  """Every image in reading order with its chapter marker and size. Remembered until the folder changes."""
  images = list_images(folder)
  state = tuple((file.name, file.stat().st_mtime_ns) for file in images)
  with _scan_lock:
    cached = _scan_cache.get(folder)
    if cached and cached[0] == state:
      return cached[1]

  pages = []
  for file in images:
    parsed = parse_page(file)
    width, height = _size(file)
    pages.append({"file": file, "chapter": parsed[1] if parsed else None, "w": width, "h": height})

  with _scan_lock:
    _scan_cache[folder] = (state, pages)
  return pages


def _size(file):
  if Image is None:
    return None, None
  try:
    with Image.open(file) as image:
      return image.size
  except Exception:
    return None, None
