"""Remembers which manga folders are already fully converted, so they are skipped the next time.

webp_converted.json looks like this:
  {"version": 3, "root": "D:/manga", "folders": {"AuthorA/Chapter 1": {"mtime": 1730000000000000000}}}

The mtime is the folder's "last changed" stamp right after converting. When pages are added or removed later the stamp
changes, so the folder is checked again. Deleting the file makes every folder be checked again.
"""
import json

import config

VERSION = 3         # raise it to make every folder be checked again
FILE = config.PROJECT_ROOT / "webp_converted.json"


def load(library):
  """{"Author/Manga": {"mtime": stamp}}. Empty when the file is missing, or belongs to another library or version."""
  try:
    data = json.loads(FILE.read_text(encoding="utf-8"))
  except (OSError, ValueError):
    return {}
  if not isinstance(data, dict) or data.get("root") != str(library) or data.get("version") != VERSION:
    return {}
  folders = data.get("folders")
  return folders if isinstance(folders, dict) else {}


def save(library, folders):
  """Returns the error, or None when it worked."""
  temp = FILE.with_suffix(".tmp")
  try:
    temp.write_text(json.dumps({"version": VERSION, "root": str(library), "folders": folders}, indent=1, ensure_ascii=False),
                    encoding="utf-8")
    temp.replace(FILE)
    return None
  except OSError as exc:
    return exc


def stamp(folder):
  try:
    return folder.stat().st_mtime_ns
  except OSError:
    return None
