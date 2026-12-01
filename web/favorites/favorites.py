"""Favorites: manga you want to keep and check again later (separate from bookmarks, which are for what you plan to read)."""
import json
import threading
import time

from config import PROJECT_ROOT

FAVORITES_FILE = PROJECT_ROOT / "favorites.json"
_lock = threading.Lock()


def read_all():
  """{folder path: {"author": ..., "manga": ..., "added": unix time}}"""
  try:
    data = json.loads(FAVORITES_FILE.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}
  except (OSError, ValueError):
    return {}


def is_favorite(folder, data=None):
  return str(folder.resolve()) in (read_all() if data is None else data)


def set_favorite(folder, author, manga, on):
  with _lock:
    data = read_all()
    key = str(folder.resolve())
    if on:
      data[key] = {"author": author, "manga": manga, "added": data.get(key, {}).get("added", time.time())}
    else:
      data.pop(key, None)
    try:
      FAVORITES_FILE.write_text(json.dumps(data, indent=1), encoding="utf-8")
    except OSError:
      pass
