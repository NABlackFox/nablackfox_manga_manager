"""What the library and author pages can change: delete a manga, merge manga."""
from core.files import recycle
from core.manga import merge
from web.shared.requests import ActionError, require_author, require_manga


def manga_delete(request):
  """To the recycle bin (never erased)."""
  folder = require_manga(request)
  error = recycle(folder)
  if error is not None:
    raise ActionError(f"Could not move it to the recycle bin: {error}", 500)
  return {"deleted": folder.name}


def merge_plan(request):
  return _merge(merge.preview, request)


def merge_run(request):
  return _merge(merge.execute, request)


def _merge(function, request):
  try:
    return function(require_author(request), request.data.get("names"))
  except merge.MergeError as exc:
    raise ActionError(str(exc)) from exc
