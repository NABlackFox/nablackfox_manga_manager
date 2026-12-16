"""Small cached JPEG previews so the grids load fast."""
import hashlib

from PIL import ImageOps

from config import PROJECT_ROOT
from core.pictures import open_picture

CACHE_FOLDER = PROJECT_ROOT / ".reader_cache"
THUMB_WIDTH = 360


def make_thumb(source):
  """Small cached JPEG of an image. Returns bytes."""
  stat = source.stat()
  key = hashlib.sha1(
      f"{source.resolve()}|{stat.st_mtime_ns}|{stat.st_size}|{THUMB_WIDTH}".encode()
  ).hexdigest()
  cached = CACHE_FOLDER / f"{key}.jpg"
  try:
    return cached.read_bytes()
  except OSError:
    pass

  with open_picture(source) as image:
    image = ImageOps.exif_transpose(image)
    try:
      image.seek(0)
    except EOFError:
      pass
    image = image.convert("RGB")
    image.thumbnail((THUMB_WIDTH, THUMB_WIDTH * 2))
    CACHE_FOLDER.mkdir(exist_ok=True)
    temp = cached.with_suffix(".tmp")
    image.save(temp, format="JPEG", quality=82)
    temp.replace(cached)
  return cached.read_bytes()
