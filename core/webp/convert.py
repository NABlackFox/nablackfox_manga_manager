"""Convert every picture of the library to .webp and give the pages proper names (0001.webp, 0002.webp ...).

convert_library tells a "report" about every step. The terminal has a report that prints
(terminal/admin_menu/convert.py), the web has one that fills a progress bar (web/admin/convert.py).
"""
import ctypes
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from PIL import ImageOps

from core.chapters.marks import rename_and_mark
from core.files import IMAGE_EXTENSIONS, list_subfolders, natural_key
from core.pages import MIN_DIGITS, PAGE_RE, MangaPages, page_name
from core.pictures import open_picture
from core.webp import finished

WEBP = ".webp"
QUALITY = 80                  # 90 = looks the same, still much smaller than jpg/png
WORKERS = min(16, max(4, (os.cpu_count() or 4) // 2))      # pictures converted at the same time: half of what the processor can do
TEMP_TAG = ".__webp_tmp__"    # marks half-written files, so they can be cleaned up


class FolderResult:
  """What happened to one folder so far. It is filled in along the way, so it is right even when the work is stopped."""

  def __init__(self):
    self.converted = self.skipped = self.failed = self.renamed = 0
    self.issues = []            # [("warn" or "bad", text)]

  def add(self, status, text):
    """One picture is done. status: "converted", "skipped" or "failed"."""
    setattr(self, status, getattr(self, status) + 1)
    if status != "converted":
      self.issues.append(("warn" if status == "skipped" else "bad", f"[{status.upper()}] {text}"))


# ---------- one picture ----------

# Converting has two halves. Making the WebP copy is slow, so WORKERS threads do it side by side; they only read the
# original and write a temporary file. Putting the copy in place is instant and is done by the caller, one at a time,
# because the web lets nobody read a page at that moment (Gate in web/shared/jobs.py).

def _work_quietly():
  """Runs once in every worker: other programs go first when they need the processor (Windows only)."""
  if sys.platform == "win32":
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetCurrentThread.restype = ctypes.c_void_p
    kernel32.SetThreadPriority.argtypes = (ctypes.c_void_p, ctypes.c_int)
    kernel32.SetThreadPriority(kernel32.GetCurrentThread(), -1)        # -1 = below normal


def _temp_file(source):
  """001.png -> 001.png.__webp_tmp__. Not an image name, so the browser never shows a half-written file as a page."""
  return source.with_name(source.name + TEMP_TAG)


def _make_webp(source):
  """Write and check the WebP copy of one picture. Changes nothing else.

  Returns (status, text). status: "made", "skipped" (somebody has to look at it) or "failed".
  """
  if source.with_suffix(WEBP).exists():    # for example 001.png and 001.webp side by side
    return "skipped", _name_taken(source)
  temp = _temp_file(source)
  try:
    with open_picture(source) as image:
      if getattr(image, "is_animated", False):
        return "skipped", f"{source.name}: animated image"        # it would lose its animation
      image = ImageOps.exif_transpose(image)
      image.load()
      transparent = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
      image.convert("RGBA" if transparent else "RGB").save(temp, format="WEBP", quality=QUALITY, method=4)
    with open_picture(temp) as check:
      check.verify()
    return "made", ""
  except Exception as exc:                 # also pictures over 16383 pixels, which WebP cannot store
    _delete(temp)
    return "failed", f"{source.name}: {exc}"


def _swap(source):
  """Put the finished copy in place (001.png -> 001.webp), then delete the original.

  Returns (status, text). status: "converted", "skipped" or "failed".
  """
  target, temp = source.with_suffix(WEBP), _temp_file(source)
  if target.exists():                      # 001.jpg and 001.png side by side: the first one took the name
    _delete(temp)
    return "skipped", _name_taken(source)
  try:
    temp.replace(target)
    source.unlink()
    return "converted", f"{source.name} -> {target.name}"
  except OSError as exc:
    _delete(temp)
    return "failed", f"{source.name}: {exc}"


def _name_taken(source):
  return f"{source.name}: {source.with_suffix(WEBP).name} already exists"


def _delete(temp):
  try:
    temp.unlink(missing_ok=True)
  except OSError:
    pass                                   # the next run deletes it


def convert_images(sources):
  """Convert pictures to .webp and keep their names (001.png -> 001.webp). Yields (status, text) for each, in order.

  status: "converted", "skipped" or "failed". An original is only deleted after its new file was written and checked.
  Copies that are not in place yet are thrown away when the caller stops early.
  """
  pool = ThreadPoolExecutor(WORKERS, initializer=_work_quietly)
  try:
    for source, making in [(source, pool.submit(_make_webp, source)) for source in sources]:
      status, text = making.result()
      yield _swap(source) if status == "made" else (status, text)
  finally:
    pool.shutdown(cancel_futures=True)     # waits for the copies that are being made right now
    for source in sources:
      _delete(_temp_file(source))


# ---------- page names ----------

def names_are_correct(files):
  """True when every page is named like 0001.webp (or 0001-chapter2.webp, an old manga), all with the same number of digits (at least 4)."""
  digits = set()
  for file in files:
    match = PAGE_RE.match(file.stem)
    if not match:
      return False
    digits.add(len(match.group(1)))
  return len(digits) <= 1 and min(digits, default=MIN_DIGITS) >= MIN_DIGITS


def plan_names(manga):
  """(renames, marks): the renames [(file, new path)] that give the pages proper names, and where the chapters start then.

  Pages that only miss zeros keep their numbers. Otherwise they are numbered from 1 in reading order.
  ([], {}) when the names are already correct: then nothing has to change.
  """
  files = manga.images
  if names_are_correct(files):
    return [], {}
  if (padded := _plan_zeros(manga)) is not None:
    return padded
  digits = max(MIN_DIGITS, len(str(len(files))))
  renames = []
  for number, file in enumerate(files, start=1):
    target = file.with_name(page_name(number, digits, file.suffix))
    if target.name != file.name:
      renames.append((file, target))
  return renames, {number: manga.chapter_of(file) for number, file in enumerate(files, start=1) if manga.chapter_of(file) is not None}


def _plan_zeros(manga):
  """The same as plan_names, but every page keeps its number (001.webp -> 0001.webp). None when that is not possible."""
  if manga.unnumbered or 0 in manga.pages:
    return None
  digits = max(MIN_DIGITS, len(str(manga.last_page)))
  targets = [(file, file.with_name(page_name(number, digits, file.suffix))) for number, file in manga.numbered]
  if len({target.name.lower() for _file, target in targets}) < len(targets):       # 1.webp and 01.webp
    return None
  try:
    marks = manga.marks()
  except ValueError:                       # two chapters start on one page
    return None
  return [(file, target) for file, target in targets if target.name != file.name], marks


# ---------- one folder ----------

def convert_folder(folder, label, result, on_progress=None, rename=True):
  """First convert the pictures that are not .webp yet, then give the pages proper names.

  result is a new FolderResult, it is filled in here. rename=False skips the names; used for the author pictures.
  on_progress(done, total) is called before the first picture and after each one.
  """
  try:
    files = sorted((f for f in folder.iterdir() if f.is_file()), key=natural_key)
  except OSError as exc:
    result.add("failed", f"{label}: {exc}")
    return

  todo = []
  for file in files:
    if TEMP_TAG in file.name:              # left over from an interrupted run
      try:
        file.unlink()
      except OSError:
        pass
    elif file.suffix.lower() in IMAGE_EXTENSIONS and file.suffix.lower() != WEBP:
      todo.append(file)

  if on_progress and todo:
    on_progress(0, len(todo))
  with closing(convert_images(todo)) as results:       # closing: also cleans up when on_progress stops the work
    for done, (status, text) in enumerate(results, start=1):
      result.add(status, text)
      if on_progress:
        on_progress(done, len(todo))

  if rename:                               # after converting, so a page that failed to convert is renamed too
    try:
      renames, marks = plan_names(MangaPages(folder))
      if renames:
        rename_and_mark(folder, renames, marks)
      result.renamed = len(renames)
    except OSError as exc:
      result.add("failed", f"{label}: could not rename pages ({exc}). Nothing was renamed.")


# ---------- the whole library ----------

def convert_library(library, report, totals):
  """Convert every author picture and every manga folder, and remember which folders are finished.

  totals (a Counter) is filled in along the way, so it is right even when the work is interrupted. Finished folders
  are remembered in that case too.
  """
  authors = list_subfolders(library)

  # 1. Forget folders that were deleted.
  remembered = finished.load(library)
  gone = [key for key in remembered if not (library / key).is_dir()]
  for key in gone:
    del remembered[key]
    report.marker_removed(key)
  totals["markers_removed"] = len(gone)

  # 2. List every manga folder first, so "3/120" can be shown.
  folders = [folder for author in authors for folder in list_subfolders(author)]
  report.found(len(authors), len(folders), len(gone))

  try:
    # 3. Pictures directly in an author folder (the author's picture).
    for author in authors:
      result = FolderResult()
      convert_folder(author, author.name, result, rename=False)
      _count(totals, result)
      if result.converted:
        report.author_image(author.name, result.converted)
      _tell_issues(report, result)

    # 4. The manga folders.
    for index, folder in enumerate(folders, start=1):
      _convert_manga(folder, library, remembered, report, totals, index, len(folders))
  finally:
    error = finished.save(library, remembered)
    if error is not None:
      report.not_remembered(f"Could not save {finished.FILE.name}: {error}")


def _convert_manga(folder, library, remembered, report, totals, index, total):
  key = folder.relative_to(library).as_posix()
  stamp = finished.stamp(folder)
  if stamp is not None and remembered.get(key, {}).get("mtime") == stamp:        # finished before, and not changed since
    totals["folders_marked"] += 1
    report.marked(index, total, key)
    return

  report.progress(index, total, key, 0, 0)
  result = FolderResult()
  try:
    convert_folder(folder, key, result, on_progress=lambda done, count: report.progress(index, total, key, done, count))
  except BaseException:                    # Stop in the web, Ctrl+C in the terminal: tell what is done, then really stop
    _count(totals, result)
    if result.converted:
      totals["folders_converted"] += 1
    if result.converted or result.issues:
      report.folder_stopped(key, result)
      _tell_issues(report, result)
    raise
  _count(totals, result)
  problem = result.skipped or result.failed
  if problem:
    totals["folders_problem"] += 1
    remembered.pop(key, None)              # check it again next time
  elif result.converted or result.renamed:
    totals["folders_converted"] += 1
  else:
    totals["folders_clean"] += 1

  report.folder_done(index, total, key, result)
  _tell_issues(report, result)
  if not problem:
    remembered[key] = {"mtime": finished.stamp(folder)}        # taken now, because renaming files changes it


def _count(totals, result):
  for name in ("converted", "skipped", "failed", "renamed"):
    totals[name] += getattr(result, name)


def _tell_issues(report, result):
  for kind, text in result.issues:
    report.issue(kind, text)
