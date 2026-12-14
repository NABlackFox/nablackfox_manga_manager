"""The reader's + Chapter button: start a new chapter on the page you are reading."""
from core.chapters.new_chapter import MarkError, apply_new_chapter, plan_new_chapter
from web.shared.requests import ActionError, require_manga


def chapter_plan(request):
  """What would happen. Changes nothing."""
  return _chapter(request, do_it=False)


def chapter_mark(request):
  return _chapter(request, do_it=True)


def _chapter(request, do_it):
  folder = require_manga(request)
  try:
    plan = plan_new_chapter(folder, int(request.data["index"]))
    if do_it:
      apply_new_chapter(plan)
  except MarkError as exc:
    raise ActionError(str(exc), 409) from exc
  return {"lines": plan.lines, "inside": plan.inside}
