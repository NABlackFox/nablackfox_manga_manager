"""Edit page: put the chapters in another order. See core/chapters/rearrange.py."""
from core.chapters.rearrange import apply_rearrange, can_rearrange, plan_rearrange, read_blocks
from core.pages import MangaPages
from web.shared.requests import ActionError, unchanged_manga


def rows(manga):
  """What the page lists: {chapters, problem}. None for a manga with fewer than two chapters.

  problem: why the chapters cannot change places, or "".
  """
  if not can_rearrange(manga):
    return None
  try:
    return {"problem": "", "chapters": [{"chapter": block.chapter, "first": block.numbers[0], "last": block.numbers[-1], "pages": len(block.numbers)}
                                        for block in read_blocks(manga)]}
  except ValueError as exc:
    return {"problem": str(exc), "chapters": []}


def _plan(request):
  manga, order = MangaPages(unchanged_manga(request)), request.data.get("order")
  if not isinstance(order, list) or any(isinstance(chapter, bool) or not isinstance(chapter, (int, float)) for chapter in order):
    raise ActionError("Choose the new order of the chapters.")
  try:
    return plan_rearrange(manga, order)
  except ValueError as exc:
    raise ActionError(str(exc), 409) from exc


def rearrange_plan(request):
  """lines and old_names: the same as for a marker, see edit.py."""
  plan = _plan(request)
  return {"lines": plan.lines, "old_names": len(plan.manga.plain_renames())}


def rearrange_run(request):
  plan = _plan(request)
  try:
    apply_rearrange(plan)
  except OSError as exc:
    raise ActionError(f"Could not change the order ({exc}). Everything was rolled back.", 500) from exc
  return {"name": plan.manga.folder.name, "warning": ""}
