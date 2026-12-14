"""Admin page: find folder names that do not fit their chapters, and fix them (same code as the terminal)."""
from core.chapters.check_names import check_folder, check_library, fix
from core.files import list_subfolders
from web.shared.requests import ActionError


def check(request):
  """Every manga whose name is not right. new_name is None when it has to be looked at first. Changes nothing."""
  return {"found": [{"author": finding.folder.parent.name, "name": finding.folder.name, "new_name": finding.new_name,
                     "why": finding.why, "sure": finding.sure} for finding in check_library(request.root)]}


def run_fix(request):
  """Rename the chosen folders. Each one is checked again, and only renamed when the result is still what was shown."""
  chosen = request.data.get("chosen")
  if not isinstance(chosen, list) or not chosen or not all(isinstance(item, dict) for item in chosen):
    raise ActionError("Select at least one folder.")
  authors = {folder.name: folder for folder in list_subfolders(request.root)}
  renamed, failed = 0, []
  for item in chosen:
    author, name = authors.get(item.get("author")), item.get("name")
    folder = next((f for f in list_subfolders(author) if f.name == name), None) if author else None
    finding = check_folder(folder) if folder else None
    if finding is None or finding.new_name is None or finding.new_name != item.get("new_name"):
      error = "it was changed since the check"
    else:
      error = fix(finding)
    if error is None:
      renamed += 1
    else:
      failed.append(f"{name}: {error}")
  return {"renamed": renamed, "failed": failed}
