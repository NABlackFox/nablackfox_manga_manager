"""Merge several manga folders of one author into one, in the order that was chosen."""
import shutil
import threading
from collections import namedtuple

from core import gallery_meta
from core.chapters.incoming import NoPages, read_incoming
from core.chapters.marks import save
from core.chapters.merged_folder import merged_name
from core.files import is_inside, list_images, list_subfolders, recycle
from core.pages import MIN_DIGITS, page_name

_Plan = namedtuple("_Plan", "folders incoming output_folder")
_one_at_a_time = threading.Lock()


class MergeError(Exception):
  """The merge was not done. The text says what that means for the files."""


def preview(author_folder, names):
  """What merging these folders would give. Changes nothing."""
  plan = _plan(author_folder, names)
  parts = plan.incoming.parts
  return {
      "order": [{"name": f.name, "pages": parts[f.name].pages, "chapters": parts[f.name].chapters, "subs": parts[f.name].subs}
                for f in plan.folders],
      "chapters": plan.incoming.chapters,
      "subs": plan.incoming.subs,
      "output_name": plan.output_folder.name,
      "pages": len(plan.incoming.pages),
  }


def execute(author_folder, names):
  """Copy the pages into a new folder, check it, then recycle the source folders. Only one merge runs at a time."""
  if not _one_at_a_time.acquire(blocking=False):
    raise MergeError("Another merge is already running. Wait for it to finish and try again.")
  try:
    return _execute(_plan(author_folder, names))
  finally:
    _one_at_a_time.release()


def _choose_folders(author_folder, names):
  """The folders with these names. They are looked up in the real folder, so a name can never point anywhere else."""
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


def _plan(author_folder, names):
  """Refused when the output folder is already in use, so whatever is in there later was put there by this merge."""
  author_folder = author_folder.resolve()
  folders = _choose_folders(author_folder, names)
  try:
    incoming = read_incoming(folders, keep_prologue=True)
  except NoPages as exc:
    raise MergeError("No image files found in the selected manga folders.") from exc
  output_folder = author_folder / merged_name(folders[0].name, incoming.chapters)
  if any(is_inside(output_folder, folder) for folder in folders):
    raise MergeError(f'The output folder name matches one of the selected folders: "{output_folder.name}".')
  if output_folder.exists() and (not output_folder.is_dir() or any(output_folder.iterdir())):
    raise MergeError(f'The folder "{output_folder.name}" already exists. Nothing was changed. '
                     "Rename or delete it first, or add the chapters to it with Edit.")
  return _Plan(folders, incoming, output_folder)


def _execute(plan):
  try:
    id_count = _fill(plan)
  except MergeError as exc:
    raise MergeError(f"{exc} The source folders were not touched.{_discard(plan.output_folder)}") from exc
  except BaseException:        # Ctrl+C in the terminal
    _discard(plan.output_folder)
    raise

  # Only now, with everything copied and checked, may the originals go.
  results = [(folder.name, recycle(folder)) for folder in plan.folders]
  return {
      "output_name": plan.output_folder.name,
      "pages": len(plan.incoming.pages),
      "chapters": plan.incoming.chapters,
      "gallery_ids": id_count,
      "recycled": [name for name, error in results if error is None],
      "recycle_errors": [{"name": name, "error": str(error)} for name, error in results if error is not None],
  }


def _fill(plan):
  """Copy all pages, numbered from 1, and write the meta.json with the gallery ids and the chapters. Returns how many gallery ids are in it."""
  pages, output_folder = plan.incoming.pages, plan.output_folder
  digits = max(MIN_DIGITS, len(str(len(pages))))
  try:
    output_folder.mkdir(parents=True, exist_ok=True)
    for number, (file, _chapter) in enumerate(pages, start=1):
      shutil.copy2(file, output_folder / page_name(number, digits, file.suffix))
  except Exception as exc:
    raise MergeError(f"Copy failed: {exc}.") from exc

  copied = len(list_images(output_folder))
  if copied != len(pages):
    raise MergeError(f"Expected {len(pages)} images in the output folder but found {copied}.")
  error, id_count = gallery_meta.write_for_merge(output_folder, plan.folders)
  if error:
    raise MergeError(f"Could not save meta.json: {error}.")
  try:
    save(output_folder, {number: chapter for number, (_file, chapter) in enumerate(pages, start=1) if chapter is not None})
  except OSError as exc:
    raise MergeError(f"Could not save the chapters: {exc}.") from exc
  return id_count


def _discard(output_folder):
  """Recycle a half-made output folder, so it is not in the way of the next try. Returns what to tell the user."""
  if not output_folder.exists():
    return ""
  error = recycle(output_folder)
  if error is None:
    return " The half-made folder was moved to the recycle bin."
  return f' The half-made folder could not be moved to the recycle bin ({error}). Delete it yourself: "{output_folder}"'
