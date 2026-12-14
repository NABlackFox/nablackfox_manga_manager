"""The pictures themselves. Every function returns (bytes, content type); a LookupError or ValueError means "not found"."""
import mimetypes

from core.pages import find_cover
from web.library.library import author_picture, scan_pages
from web.library.thumbs import make_thumb
from web.shared.requests import find_author, find_manga


def cover(request):
  """The small cover of a manga, or the small picture of an author when no manga is given."""
  if request.query.get("m"):
    file = find_cover(_found(find_manga(request)))
  else:
    file = author_picture(_found(find_author(request)))
  return make_thumb(_found(file)), "image/jpeg"


def page_thumb(request):
  return make_thumb(_page(request)), "image/jpeg"


def page(request):
  """A page in full size, as it is on the disk."""
  file = _page(request)
  return file.read_bytes(), mimetypes.guess_type(file.name)[0] or "application/octet-stream"


def _page(request):
  """The file of page ?i=0, 1, 2 ... in reading order."""
  pages = scan_pages(_found(find_manga(request)))
  index = int(request.query.get("i", ""))
  if not 0 <= index < len(pages):
    raise LookupError
  return pages[index]["file"]


def _found(thing):
  if thing is None:
    raise LookupError
  return thing
