"""Shared merge workflow used by both the terminal and local web interfaces."""
from pathlib import Path
import threading

from terminal.shared.utils import is_inside, list_images, list_subfolders
from terminal.author_menu.shared import merge_manga, merged_meta


class MergeError(Exception):
  """A merge could not safely be completed."""


_execution_lock = threading.Lock()


def resolve_selection(author_folder, names):
  """Resolve an ordered list of direct manga subfolders; never trust request paths."""
  if not isinstance(names, list) or len(names) < 2:
    raise MergeError("Select at least two manga to merge.")
  if any(not isinstance(name, str) or not name or name in (".", "..") for name in names):
    raise MergeError("Invalid manga selection.")
  if len(set(names)) != len(names):
    raise MergeError("A manga can only be selected once.")
  available = {folder.name: folder for folder in list_subfolders(author_folder)}
  if any(name not in available for name in names):
    raise MergeError("One or more selected manga no longer exist. Refresh the library and try again.")
  return [available[name] for name in names]


def prepare(author_folder, folders):
  """Build a read-only preview of the exact merge order and output. Refused when the output folder is already in use."""
  author_folder = Path(author_folder).resolve()
  folders = resolve_selection(author_folder, [folder.name for folder in folders])
  plan = merge_manga.build_plan(folders)
  if not plan:
    raise MergeError("No image files found in the selected manga folders.")
  chapter_total, chapter_counts = merge_manga.count_chapters(plan)
  output_name = merge_manga.build_merged_name(folders[0].name, chapter_total)
  output_folder = author_folder / output_name
  if any(is_inside(output_folder, folder) for folder in folders):
    raise MergeError(f'The output folder name matches one of the selected folders: "{output_name}".')
  if output_folder.exists() and (not output_folder.is_dir() or any(output_folder.iterdir())):
    raise MergeError(f'The folder "{output_name}" already exists. Nothing was changed. '
                     "Rename or delete it first, or add the chapters to it with Edit.")
  page_counts = {}
  for _file, label in plan:
    page_counts[label] = page_counts.get(label, 0) + 1
  return {
      "folders": folders,
      "plan": plan,
      "output_folder": output_folder,
      "output_name": output_name,
      "pages": len(plan),
      "page_counts": page_counts,
      "chapters": chapter_total,
      "chapter_counts": chapter_counts,
  }


def preview(author_folder, names):
  folders = resolve_selection(Path(author_folder), names)
  result = prepare(author_folder, folders)
  return {
      "order": [{"name": folder.name, "pages": result["page_counts"].get(folder.name, 0),
                 "chapters": result["chapter_counts"].get(folder.name, 0)} for folder in folders],
      "chapters": result["chapters"],
      "output_name": result["output_name"],
      "pages": result["pages"],
  }


def _discard(output_folder):
  """Recycle a half-made output folder, so it is not in the way of the next try. Returns what to tell the user.

  Only called for a folder this merge filled itself: prepare() made sure it was new or empty.
  """
  if not output_folder.exists():
    return ""
  _folder, error = next(merge_manga.recycle_folders([output_folder]))
  if error is None:
    return " The half-made folder was moved to the recycle bin."
  return f' The half-made folder could not be moved to the recycle bin ({error}). Delete it yourself: "{output_folder}"'


def _execute(author_folder, names):
  """Copy and verify pages, write merged metadata, then recycle source folders."""
  folders = resolve_selection(Path(author_folder), names)
  result = prepare(author_folder, folders)
  output_folder = result["output_folder"]
  plan = result["plan"]

  try:
    try:
      for _number, _total in merge_manga.copy_pages(plan, output_folder):
        pass
    except Exception as exc:
      raise MergeError(f"Copy failed: {exc}. The source folders were not touched.") from exc

    copied = len(list_images(output_folder))
    if copied != len(plan):
      raise MergeError(f"Expected {len(plan)} images in the output folder but found {copied}. The source folders were not touched.")

    meta_error, id_count = merged_meta.write_for_merge(output_folder, folders)
    if meta_error:
      raise MergeError(f"Could not save meta.json: {meta_error}. The source folders were not touched.")
  except MergeError as exc:
    raise MergeError(f"{exc}{_discard(output_folder)}") from exc
  except BaseException:        # Ctrl+C in the terminal
    _discard(output_folder)
    raise

  recycled, recycle_errors = [], []
  for folder, error in merge_manga.recycle_folders(folders):
    if error is None:
      recycled.append(folder.name)
    else:
      recycle_errors.append({"name": folder.name, "error": str(error)})

  return {
      "output_name": output_folder.name,
      "pages": len(plan),
      "chapters": result["chapters"],
      "gallery_ids": id_count,
      "recycled": recycled,
      "recycle_errors": recycle_errors,
  }


def execute(author_folder, names):
  """Run one merge at a time across terminal and web callers."""
  if not _execution_lock.acquire(blocking=False):
    raise MergeError("Another merge is already running. Wait for it to finish and try again.")
  try:
    return _execute(author_folder, names)
  finally:
    _execution_lock.release()
