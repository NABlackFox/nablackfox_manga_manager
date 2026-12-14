"""Apply a change to a merged folder from start to finish. Used by the terminal screens and the web edit page."""
from collections import namedtuple

from terminal.shared.utils import list_images
from terminal.author_menu.shared import merged_meta, splice

# id_count: gallery ids now in meta.json, recycled: [(folder, error or None)], rename_error: None when the rename worked
ChangeResult = namedtuple("ChangeResult", "id_count recycled rename_error")


class ChangeError(Exception):
  """The change was not finished. step: "splice" (rolled back), "count" or "meta"; hint: what that means for the files."""

  def __init__(self, step, message, hint):
    super().__init__(message)
    self.step, self.hint = step, hint


def apply_change(folder, plan, info, new_folders, renamed_folder, progress=None):
  """Run the plan, check the result, save the ids, then recycle what is not needed any more and rename the folder."""
  try:
    old_dir = splice.apply_splice(folder, plan, progress=progress)
  except Exception as exc:
    raise ChangeError("splice", str(exc), "Everything was rolled back. Nothing was changed.") from exc

  expected = len(info.all_images) - len(plan.removed) + len(plan.placements)
  found = len(list_images(folder))
  if found != expected:
    raise ChangeError("count", f"expected {expected} images but found {found}.",
                      "Nothing was recycled or renamed. Please check the folder.")

  # the new chapter folders (and their meta.json) are about to go to the recycle bin: keep their ids first
  meta_error, id_count = merged_meta.write_for_added(folder, new_folders)
  if meta_error:
    raise ChangeError("meta", f"Could not update meta.json: {meta_error}",
                      "Nothing was recycled or renamed. Please check the folder.")

  to_recycle = ([old_dir] if old_dir else []) + list(new_folders)
  recycled = [(item, splice.recycle(item)) for item in to_recycle]

  rename_error = None
  if renamed_folder is not None:
    try:
      folder.rename(renamed_folder)
    except Exception as exc:
      rename_error = exc
  return ChangeResult(id_count, recycled, rename_error)
