"""Looking at folders, and the recycle bin."""
import re
from pathlib import Path

from send2trash import send2trash

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}


def natural_key(path_or_text):
  """Sort key that orders names by the numbers inside them (2 before 10)."""
  name = path_or_text.name if isinstance(path_or_text, Path) else str(path_or_text)
  return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def list_subfolders(folder):
  """The folders inside a folder in natural order, without hidden ones. Empty when it cannot be read."""
  try:
    folders = [f for f in folder.iterdir() if f.is_dir() and not f.name.startswith(".")]
  except OSError:
    return []
  return sorted(folders, key=natural_key)


def list_images(folder):
  """The pictures directly inside a folder in reading order. Empty when it cannot be read."""
  try:
    images = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS]
  except OSError:
    return []
  return sorted(images, key=natural_key)


def is_inside(child, parent):
  """True if child is the same as parent or sits somewhere inside it."""
  try:
    child, parent = child.resolve(), parent.resolve()
    return child == parent or parent in child.parents
  except Exception:
    return False


def recycle(path):
  """Move a file or folder to the recycle bin. Returns the error, or None when it worked."""
  try:
    send2trash(str(path))
    return None
  except Exception as exc:
    return exc
