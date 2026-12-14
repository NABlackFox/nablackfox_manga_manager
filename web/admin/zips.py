"""Admin page: grab downloaded zips into the author folders and unzip them (same code as the terminal)."""
import re

from config import ZIP_SOURCE_FOLDER
from terminal.admin_menu.grab_zip_files import grab_zip_files as grab
from terminal.author_menu.unzip_manga import unzip_manga
from terminal.shared.utils import list_subfolders, natural_key
from web.admin.jobs import ActionError, Stopped

FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)


def _downloaded():
  try:
    return sorted(grab.list_downloaded_zips(ZIP_SOURCE_FOLDER), key=natural_key)
  except OSError as exc:
    raise ActionError(f"The download folder cannot be read: {ZIP_SOURCE_FOLDER}", 404) from exc


def _size(file):
  try:
    return file.stat().st_size
  except OSError:
    return 0


# ---------- looking ----------

def downloads(request):
  """The zips in the download folder, each with the author folder it belongs to (None when no folder matches)."""
  authors = list_subfolders(request.root)
  zips = []
  for file in _downloaded():
    author = grab.find_matching_author(file.name, authors)
    zips.append({
        "name": file.name,
        "size": _size(file),
        "author": author.name if author else None,
        "clash": bool(author and (author / file.name).exists()),     # that author already has a zip with this name
        "names": grab.extract_author_candidates(file.name),          # what a new author folder could be called
    })
  return {"source": str(ZIP_SOURCE_FOLDER), "authors": [f.name for f in authors], "zips": zips}


def waiting(request):
  """The zips that sit in author folders and are not unzipped yet."""
  found = []
  for author in list_subfolders(request.root):
    new, done = unzip_manga.find_new_zips(author)
    if new or done:
      found.append({"author": author.name, "zips": [{"name": z.name, "size": _size(z)} for z in new], "already": done})
  return {"authors": found}


# ---------- changing ----------

def create_author(request):
  """A new author folder for one zip. Like in the terminal, no zip is moved by this."""
  zip_name, name = request.data.get("zip"), request.data.get("name")
  if not isinstance(name, str) or not isinstance(zip_name, str):
    raise ActionError("Give the folder a name.")
  name = name.strip()
  candidates = grab.extract_author_candidates(zip_name)
  if not name or FORBIDDEN.search(name) or name[0] == "." or name[-1] == "." or RESERVED.fullmatch(name) or len(name) > 120:
    raise ActionError(f'"{name}" cannot be used as a folder name.')
  fits = bool(candidates) and grab.normalize_name(name) and grab.name_matches_candidates(name, candidates)
  if not fits and name not in candidates:
    raise ActionError("That name would not match this zip next time. Use the first name exactly, "
                      "or the first whole words of the second one.")
  same = grab.find_same_folder(request.root, name) if grab.normalize_name(name) else None
  if same is not None or (request.root / name).exists():
    raise ActionError(f"The folder already exists: {same.name if same else name}", 409)
  (request.root / name).mkdir()
  return {"created": name}


def _unzip(job, files, done, total):
  """Unzip files one by one. Yields every zip that was unzipped (so a Stop keeps the count)."""
  results = unzip_manga.unzip_moved(files)
  for file in files:
    job.check()
    job.step(done, total, f"Unzipping {file.name}")
    _file, status, error = next(results)
    done += 1
    if status == "ok":
      job.say("ok", f"Unzipped  {file.name}")
      yield file
    elif status == "skipped":
      job.say("warn", f"Skipped  {file.name}  (a folder with this name already exists)")
    else:
      job.say("bad", f"Not unzipped  {file.name}  ({error})")
  job.step(total, total)


def start_grab(request):
  """Move the chosen zips into the chosen author folders, then unzip them."""
  moves = request.data.get("moves")
  if not isinstance(moves, list) or not moves:
    raise ActionError("Select at least one zip.")
  zips = {f.name: f for f in _downloaded()}
  authors = {f.name: f for f in list_subfolders(request.root)}
  plan = []
  for move in moves:
    file, author = zips.pop(move["zip"], None), authors.get(move["author"])     # pop: a zip can only go once
    if file is None:
      raise ActionError(f'The zip is not in the download folder any more: {move["zip"]}', 409)
    if author is None:
      raise ActionError(f'There is no author folder named "{move["author"]}".', 409)
    plan.append((file, author))

  def work(job):
    moved, unzipped, failed, total, stopped = [], [], 0, len(plan) * 2, ""
    try:
      for number, (file, author) in enumerate(plan):
        job.check()
        job.step(number, total, f"Moving {file.name}")
        try:
          moved.append(grab.move_zip(file, author))
          job.say("ok", f"Moved  {file.name}  to  {author.name}")
        except OSError as exc:
          failed += 1
          job.say("bad", f"Not moved  {file.name}  ({exc})")
      for file in _unzip(job, moved, total - len(moved), total):
        unzipped.append(file)
    except Stopped:
      stopped = "Stopped. "
    note = " Moved zips that were not unzipped stay in the author folder." if len(unzipped) < len(moved) else ""
    return f"{stopped}Moved {len(moved)}, unzipped {len(unzipped)}" + (f", could not move {failed}." if failed else ".") + note

  request.jobs.start("grab", work)
  return {}


def start_unzip(request):
  """Unzip zips that already sit in author folders."""
  wanted = request.data.get("zips")
  if not isinstance(wanted, list) or not wanted:
    raise ActionError("Select at least one zip.")
  authors = {f.name: f for f in list_subfolders(request.root)}
  files = []
  for item in wanted:
    author = authors.get(item["author"])
    new = {z.name: z for z in unzip_manga.find_new_zips(author)[0]} if author else {}
    if item["zip"] not in new:
      raise ActionError(f'This zip is not waiting any more: {item["zip"]}', 409)
    if new[item["zip"]] not in files:
      files.append(new[item["zip"]])

  def work(job):
    unzipped, stopped = [], ""
    try:
      for file in _unzip(job, files, 0, len(files)):
        unzipped.append(file)
    except Stopped:
      stopped = "Stopped. "
    note = " The others were kept as they are." if len(unzipped) < len(files) else ""
    return f"{stopped}Unzipped {len(unzipped)} of {len(files)}.{note}"

  request.jobs.start("unzip", work)
  return {}
