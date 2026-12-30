"""The meta.json of a manga: which gallery it is, or for a merged manga which galleries it was made from.

This file reads the ids and writes merged files. What the web shows is cleaned up in web/library/meta.py.

A downloaded manga has   {"id": 374818, "title": {...}, "tags": [...], ...}
A merged manga has       {"id": 374818, "ids": [374818, 374819, 374820], "tags": [...], ...}

"ids" holds the gallery id of every original chapter (the order does not matter; "id" is the first one, so
a tool that only knows the old form still sees one id). Both forms are read everywhere.
The tags are NOT merged: they come from the first original that has any. Chapters of one series carry
similar tags, so a missing one is not a problem. The title and the like count are left out on purpose:
the first chapter's title would be wrong for the whole book (the folder name says "Chapters 1-3").
"""
import json
import os
import re

META_NAME = "meta.json"
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_IDS = 1000
MAX_TAGS = 300
KEPT = ("upload_date", "scanlator", "tags")      # taken from the first original that has tags

FROM_NAME = re.compile(r"nhentai-(\d+)", re.IGNORECASE)
FROM_MERGED = re.compile(r"\]\s+(\d{1,8})\s")   # merged folders: "[Author] 325605 Title Chapters 1-3"


def _id(value):
  return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def read(folder):
  """The raw meta.json of a folder as a dict, or None (missing, broken, too big, not an object)."""
  path = folder / META_NAME
  try:
    if path.stat().st_size > MAX_FILE_BYTES:
      return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
  except (OSError, ValueError, RecursionError):          # RecursionError: thousands of lists inside each other
    return None
  return data if isinstance(data, dict) else None


def ids_in(meta):
  """Every gallery id a meta dict names: "ids": [...], and "id" as a number or as a list."""
  found = []
  if not isinstance(meta, dict):
    return found
  for raw in (meta.get("ids"), meta.get("id")):
    for value in raw if isinstance(raw, list) else [raw]:
      value = _id(value)
      if value is not None and value not in found:
        found.append(value)
  return found[:MAX_IDS]


def ids_of(folder, meta=None):
  """The ids of one folder: from its meta.json, else from its name (nhentai-<id> ...)."""
  found = ids_in(meta if meta is not None else read(folder))
  if found:
    return found
  name = folder.name
  from_name = [int(m) for m in FROM_NAME.findall(name)]
  if not from_name and "Chapters 1-" in name:
    from_name = [int(m) for m in FROM_MERGED.findall(name)][:1]
  return list(dict.fromkeys(from_name))


def _compose(ids, source, base=None):
  """base (kept as it is) + the ids + the tags/dates of source when base has none."""
  meta = dict(base or {})
  if ids:
    meta["id"] = ids[0]
    meta["ids"] = ids[:MAX_IDS]
  if source and not meta.get("tags"):
    for key in KEPT:
      value = source.get(key)
      if key == "tags":
        value = value[:MAX_TAGS] if isinstance(value, list) else None
      if value not in (None, "", []) and key not in meta:
        meta[key] = value
  return meta or None


def for_merge(folders):
  """The meta dict for a new merged folder made from `folders` (in order), or None when they name nothing."""
  ids, source = [], None
  for folder in folders:
    meta = read(folder)
    for gallery_id in ids_of(folder, meta):
      if gallery_id not in ids:
        ids.append(gallery_id)
    if source is None and meta and isinstance(meta.get("tags"), list) and meta["tags"]:
      source = meta
  return _compose(ids, source)


def for_added(merged_folder, new_folders):
  """The meta dict for a merged folder after pages of `new_folders` were put into it, or None when nothing is known."""
  base = read(merged_folder)
  ids = ids_of(merged_folder, base)
  added = for_merge(new_folders)
  for gallery_id in (added or {}).get("ids", []):
    if gallery_id not in ids:
      ids.append(gallery_id)
  return _compose(ids, added, base)


def with_info(folder, meta, info):
  """The meta dict (or None) of a folder with the newer information of its gallery from the site. The rest stays as it is.

  A merged manga only gets KEPT: the title and the likes of its first chapter would be wrong for the whole book.
  """
  ids = ids_of(folder, meta)
  merged = len(ids) > 1 or "Chapters 1-" in folder.name and not (meta or {}).get("title")
  new = dict(meta or {})
  if not ids_in(meta):
    new["id"] = ids[0]
  for key, value in info.items():
    if value not in (None, "", [], {}) and (key in KEPT or not merged):
      new[key] = value
  return new


def write(folder, meta):
  """Save meta.json in folder (all or nothing). Returns an error text, or None.

  A broken character (half an emoji) is saved as "?". It cannot be written, and is no reason to stop a merge halfway.
  """
  if not meta:
    return None
  path = folder / META_NAME
  temp = folder / (META_NAME + ".tmp")
  try:
    temp.write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", errors="replace")
    os.replace(temp, path)
    return None
  except (OSError, ValueError, RecursionError) as exc:
    try:
      temp.unlink()
    except OSError:
      pass
    return str(exc)


def write_for_merge(output_folder, source_folders):
  """Merge: save the ids (and tags) of the sources. -> (error or None, number of ids written)."""
  meta = for_merge(source_folders)
  return write(output_folder, meta), len((meta or {}).get("ids", []))
