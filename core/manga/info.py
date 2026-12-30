"""Fill in the meta.json of manga that are already here: which ones need it, and saving it. Asking the site is core/site/info.py."""
from collections import namedtuple

from core import gallery_meta
from core.files import list_images, list_subfolders

MISSING, NO_MAKER, ALL = "missing", "no_maker", "all"
# folders: the manga that can be filled in. no_number: how many have no gallery number. broken: how many have a meta.json that cannot be read
Plan = namedtuple("Plan", "folders no_number broken")


def plan_info(authors, which):
  """What to ask the site for in these author folders. Changes nothing.

  which: MISSING no tags at all, NO_MAKER no artist and no group in the tags, ALL every manga.
  """
  folders, no_number, broken = [], 0, 0
  for author in authors:
    for folder in list_subfolders(author):
      meta = gallery_meta.read(folder)
      if not _wanted(meta, which) or not list_images(folder):
        continue
      if meta is None and (folder / gallery_meta.META_NAME).exists():
        broken += 1
      elif not any(gallery_meta.ids_of(folder, meta)):
        no_number += 1
      else:
        folders.append(folder)
  return Plan(folders, no_number, broken)


def _wanted(meta, which):
  tags = (meta or {}).get("tags")
  tags = tags if isinstance(tags, list) else []
  if which == MISSING:
    return not tags
  return which == ALL or not any(isinstance(tag, dict) and tag.get("type") in ("artist", "group") for tag in tags)


def number_of(folder):
  """The gallery the site is asked for: the only one, or the first one of a merged manga. None when there is none, or when the
  meta.json is broken: it is never overwritten."""
  meta = gallery_meta.read(folder)
  if meta is None and (folder / gallery_meta.META_NAME).exists():
    return None
  return next((number for number in gallery_meta.ids_of(folder, meta) if number), None)


def apply_info(folder, info):
  """Save what the site said (core/site/info.py). Returns if anything changed. Raises OSError.

  Everything else in the file stays, above all the chapters (core/chapters/marks.py).
  """
  if number_of(folder) is None:
    raise OSError("its meta.json is broken or has no gallery number")
  before = gallery_meta.read(folder)
  after = gallery_meta.with_info(folder, before, info)
  if after == before:
    return False                               # the date of the folder stays too, so the WebP conversion does not look at it again
  error = gallery_meta.write(folder, after)
  if error:
    raise OSError(error)
  return True
