"""Small cached JPEG previews so the grids load fast."""
import hashlib
import io
import uuid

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
    data = io.BytesIO()
    image.save(data, format="JPEG", quality=82)
  _remember(cached, data.getvalue())
  return data.getvalue()


def _remember(cached, data):
  """The page often asks twice for one picture (as the cover and as page 1), so every request writes a file of its own first.
  When saving does not work, the picture is simply made again next time."""
  temp = cached.with_name(f"{uuid.uuid4().hex}.tmp")
  try:
    CACHE_FOLDER.mkdir(exist_ok=True)
    temp.write_bytes(data)
    temp.replace(cached)
  except OSError:
    try:
      temp.unlink(missing_ok=True)
    except OSError:
      pass
