"""Edit page > Start chapter here: start a new chapter on the chosen page."""
from core.chapters.new_chapter import MarkError, apply_new_chapter, plan_new_chapter
from web.shared.requests import ActionError, unchanged_manga


def new_plan(request):
  """What would happen. Changes nothing."""
  return _chapter(request, do_it=False)


def new_run(request):
  return _chapter(request, do_it=True)


def _chapter(request, do_it):
  """index: the picture in reading order, from 0. sub: true for a sub chapter.

  chapter: the number it gets, name: what the folder is called after this, warning: what did not work although the chapter was added.

  old_names: how many file names lose an old chapter marker.
  """
  folder, rename_error = unchanged_manga(request), None
  try:
    plan = plan_new_chapter(folder, int(request.data["index"]), request.data.get("sub") is True)
    if do_it:
      rename_error = apply_new_chapter(plan)
  except MarkError as exc:
    raise ActionError(str(exc), 409) from exc
  renamed = plan.renamed_folder is not None and rename_error is None
  return {"chapter": plan.chapter, "lines": plan.lines, "inside": plan.inside, "old_names": len(plan.manga.plain_renames()),
          "name": (plan.renamed_folder if renamed else folder).name,
          "warning": f"The chapter was added, but the folder could not be renamed ({rename_error})." if rename_error else ""}
