"""Small cached JPEG previews so the grids load fast. The ones nobody looked at for a while are deleted at the next start."""
import hashlib
import io
import os
import time
import uuid

from PIL import ImageOps

from config import PROJECT_ROOT
from core.pictures import open_picture

CACHE_FOLDER = PROJECT_ROOT / ".reader_cache"
THUMB_WIDTH = 360
KEEP_DAYS = 30                 # after the last time a preview was shown
DAY = 24 * 60 * 60


def make_thumb(source):
  """Small cached JPEG of an image. Returns bytes."""
  stat = source.stat()
  key = hashlib.sha1(
      f"{source.resolve()}|{stat.st_mtime_ns}|{stat.st_size}|{THUMB_WIDTH}".encode()
  ).hexdigest()
  cached = CACHE_FOLDER / f"{key}.jpg"
  try:
    data = cached.read_bytes()
    _still_used(cached)
    return data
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


def _still_used(cached):
  """The date of a preview says when it was last shown (one day more or less, so not every look writes to the disk)."""
  if time.time() - cached.stat().st_mtime > DAY:
    try:
      os.utime(cached)
    except OSError:
      pass


def clean_cache():
  """Delete the previews that were not shown for KEEP_DAYS, for example of manga that were merged or deleted since then.

  A preview that is needed again is simply made again.
  """
  oldest = time.time() - KEEP_DAYS * DAY
  try:
    with os.scandir(CACHE_FOLDER) as entries:
      old = [entry.path for entry in entries if entry.is_file() and entry.stat().st_mtime < oldest]
  except OSError:
    return                       # there is no cache yet
  for file in old:
    try:
      os.unlink(file)
    except OSError:
      pass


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
