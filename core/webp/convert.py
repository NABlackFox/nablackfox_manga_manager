"""Convert every picture of the library to .webp and give the pages proper names (001.webp, 002.webp ...).

convert_library tells a "report" about every step. The terminal has a report that prints
(terminal/admin_menu/convert.py), the web has one that fills a progress bar (web/admin/convert.py).
"""
from collections import namedtuple

from PIL import Image, ImageOps

from core.files import IMAGE_EXTENSIONS, list_images, list_subfolders, natural_key
from core.pages import MIN_DIGITS, PAGE_RE, page_name, parse_page
from core.renames import rename_all
from core.webp import finished

WEBP = ".webp"
QUALITY = 80                  # 90 = looks the same, still much smaller than jpg/png
TEMP_TAG = ".__webp_tmp__"    # marks half-written files, so they can be cleaned up

# What happened to one folder. issues: [("warn" or "bad", text)]
FolderResult = namedtuple("FolderResult", "converted skipped failed renamed issues")


# ---------- one picture ----------

def convert_image(source):
  """Convert one picture to .webp and keep its name (001.png -> 001.webp).

  The original is only deleted after the new file was written and checked.
  Returns (status, text). status: "converted", "skipped" (somebody has to look at it) or "failed".
  """
  target = source.with_suffix(WEBP)
  if target.exists():                      # for example 001.png and 001.webp side by side
    return "skipped", f"{source.name}: {target.name} already exists"

  temp = source.with_name(source.stem + TEMP_TAG + WEBP)
  try:
    with Image.open(source) as image:
      if getattr(image, "is_animated", False):
        return "skipped", f"{source.name}: animated image"        # it would lose its animation
      image = ImageOps.exif_transpose(image)
      image.load()
      transparent = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
      image.convert("RGBA" if transparent else "RGB").save(temp, format="WEBP", quality=QUALITY, method=4)
    with Image.open(temp) as check:
      check.verify()
    temp.replace(target)
    source.unlink()
    return "converted", f"{source.name} -> {target.name}"
  except Exception as exc:                 # also pictures over 16383 pixels, which WebP cannot store
    try:
      if temp.exists():
        temp.unlink()
    except OSError:
      pass
    return "failed", f"{source.name}: {exc}"


# ---------- page names ----------

def names_are_correct(files):
  """True when every page is named like 001.webp or 001-chapter2.webp, all with the same number of digits (at least 3)."""
  digits = set()
  for file in files:
    match = PAGE_RE.match(file.stem)
    if not match:
      return False
    digits.add(len(match.group(1)))
  return len(digits) <= 1 and min(digits, default=MIN_DIGITS) >= MIN_DIGITS


def plan_names(files):
  """The renames [(file, new path)] that number the pages in reading order. Empty when the names are already correct.

  A chapter marker (-chapter2) stays on its page.
  """
  if names_are_correct(files):
    return []
  digits = max(MIN_DIGITS, len(str(len(files))))
  renames = []
  for number, file in enumerate(files, start=1):
    _old_number, chapter = parse_page(file) or (None, None)
    target = file.with_name(page_name(number, digits, file.suffix, chapter))
    if target.name != file.name:
      renames.append((file, target))
  return renames


# ---------- one folder ----------

def convert_folder(folder, label, on_progress=None, rename=True):
  """First convert the pictures that are not .webp yet, then give the pages proper names.

  rename=False skips the names; used for the author pictures. on_progress(done, total) is called before the first
  picture and after each one.
  """
  counts, issues = {"converted": 0, "skipped": 0, "failed": 0}, []
  try:
    files = sorted((f for f in folder.iterdir() if f.is_file()), key=natural_key)
  except OSError as exc:
    return FolderResult(0, 0, 1, 0, [("bad", f"[FAILED] {label}: {exc}")])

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
  for done, file in enumerate(todo, start=1):
    status, text = convert_image(file)
    counts[status] += 1
    if status == "skipped":
      issues.append(("warn", f"[SKIPPED] {text}"))
    elif status == "failed":
      issues.append(("bad", f"[FAILED] {text}"))
    if on_progress:
      on_progress(done, len(todo))

  renamed = 0
  if rename:                               # after converting, so a page that failed to convert is renamed too
    try:
      renames = plan_names(list_images(folder))
      rename_all(renames)
      renamed = len(renames)
    except OSError as exc:
      issues.append(("bad", f"[FAILED] {label}: could not rename pages ({exc}). Nothing was renamed."))
      counts["failed"] += 1
  return FolderResult(**counts, renamed=renamed, issues=issues)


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
      result = convert_folder(author, author.name, rename=False)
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
  result = convert_folder(folder, key, on_progress=lambda done, count: report.progress(index, total, key, done, count))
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
