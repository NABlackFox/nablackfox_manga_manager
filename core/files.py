"""Looking at folders, and the recycle bin."""
import os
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
    with os.scandir(folder) as entries:        # much faster than iterdir: Windows tells what a file and what a folder is in one go
      names = [entry.name for entry in entries if not entry.name.startswith(".") and entry.is_dir()]
  except OSError:
    return []
  return [folder / name for name in sorted(names, key=natural_key)]


def is_image_name(name):
  return os.path.splitext(name)[1].lower() in IMAGE_EXTENSIONS


def list_images(folder):
  """The pictures directly inside a folder in reading order. Empty when it cannot be read."""
  try:
    with os.scandir(folder) as entries:
      names = [entry.name for entry in entries if is_image_name(entry.name) and entry.is_file()]
  except OSError:
    return []
  return [folder / name for name in sorted(names, key=natural_key)]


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
