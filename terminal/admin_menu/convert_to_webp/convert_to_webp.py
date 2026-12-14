from collections import Counter
from pathlib import Path
from config import PROJECT_ROOT
from PIL import Image, ImageOps
import json
import os
import shutil

from core.files import IMAGE_EXTENSIONS, list_subfolders, natural_key
from core.pages import PAGE_RE, page_name
from terminal.shared.utils import GREEN, YELLOW, RED, DIM, RESET


TARGET_EXT = ".webp"
WEBP_QUALITY = 80          # 90 = visually identical, still much smaller than jpg/png
TEMP_TAG = ".__webp_tmp__"  # marks half-written files so they can be cleaned up
BAR_WIDTH = 20             # width of the progress bar, in characters
RENAME_TAG = ".__rename_tmp__"  # temporary names used while renumbering pages
MIN_DIGITS = 3             # pages are named 001, 002, ... (more digits only for 1000+ pages)
MARKER_VERSION = 2         # bump it to make every folder be checked again

# Remembers which chapter folders are already fully converted.
MARKER_FILE = PROJECT_ROOT / "webp_converted.json"


# Recognize only the first page's expected names, in priority order.
# Plain numbers come first; the "-chapter1" ones are the first page of a
# merged folder that has chapter markers (e.g. 001-chapter1.png).
FIRST_PAGE_NAMES = (
    "1", "01", "001",
    "1-chapter1", "01-chapter1", "001-chapter1",
)

def find_first_image(chapter_folder):
    """Find the first page using a fixed filename priority."""
    candidates = {}

    try:
        with os.scandir(chapter_folder) as entries:
            for entry in entries:
                if not entry.is_file():
                    continue

                path = Path(entry.name)

                if path.suffix.lower() not in IMAGE_EXTENSIONS:
                    continue

                if path.stem in FIRST_PAGE_NAMES:
                    candidates.setdefault(path.stem, []).append(
                        chapter_folder / entry.name
                    )

    except OSError as exc:
        return None, str(exc)

    for name in FIRST_PAGE_NAMES:
        if name in candidates:
            # If multiple extensions share the same number,
            # choose a consistent filename order.
            return sorted(
                candidates[name],
                key=lambda p: (p.suffix.lower(), p.name.lower())
            )[0]

    return None


# ---------- converted-folder markers ----------
# webp_converted.json looks like:
#   {"version": 2, "root": "D:/manga", "folders": {"AuthorA/Chapter 1": {"mtime": 1730000000000000000}}}
# The mtime is the folder's "last changed" stamp taken right after conversion.
# If pages are added/removed later the stamp changes, so the folder is checked again.

def load_markers(manga_root):
    try:
        data = json.loads(MARKER_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

    # Marker file belongs to another library location, or was written before the
    # renaming step existed (those folders were never checked for names): start fresh.
    if (not isinstance(data, dict) or data.get("root") != str(manga_root)
            or data.get("version") != MARKER_VERSION):
        return {}

    folders = data.get("folders")
    return folders if isinstance(folders, dict) else {}


def save_markers(manga_root, markers):
    temp = MARKER_FILE.with_suffix(".tmp")
    try:
        temp.write_text(
            json.dumps({"version": MARKER_VERSION, "root": str(manga_root), "folders": markers},
                       indent=1, ensure_ascii=False),
            encoding="utf-8",
        )
        temp.replace(MARKER_FILE)
    except OSError as exc:
        print(f"{RED}Could not save {MARKER_FILE.name}: {exc}{RESET}")


def folder_stamp(folder):
    try:
        return folder.stat().st_mtime_ns
    except OSError:
        return None


# ---------- conversion ----------

def convert_image_to_webp(source):
    """Convert one image to .webp, keeping its filename (001.png -> 001.webp).

    Returns (status, message). status is one of:
    "already" (is .webp), "skipped" (needs a look), "converted", "failed".
    """
    if source.suffix.lower() == TARGET_EXT:
        return "already", "already .webp"

    target = source.with_suffix(TARGET_EXT)

    # Never overwrite another file (e.g. 001.png and 001.jpg both present).
    if target.exists():
        return "skipped", f"{source.name}: {target.name} already exists"

    temp = source.with_name(source.stem + TEMP_TAG + TARGET_EXT)

    try:
        with Image.open(source) as image:
            # Animated files would lose their animation: leave them alone.
            if getattr(image, "is_animated", False):
                return "skipped", f"{source.name}: animated image"

            image = ImageOps.exif_transpose(image)
            image.load()

            # Keep transparency if there is any, otherwise plain RGB.
            has_alpha = image.mode in ("RGBA", "LA") or (
                image.mode == "P" and "transparency" in image.info
            )
            output = image.convert("RGBA" if has_alpha else "RGB")

            output.save(temp, format="WEBP", quality=WEBP_QUALITY, method=4)

        # Verify that the temporary output can be opened.
        with Image.open(temp) as check:
            check.verify()

        # Publish the converted image only after successful verification.
        temp.replace(target)

        # Delete the original only after the new file exists and is valid.
        source.unlink()

        return "converted", f"{source.name} -> {target.name}"

    except Exception as exc:
        try:
            if temp.exists():
                temp.unlink()
        except OSError:
            pass

        # WebP cannot store images taller/wider than 16383 px.
        return "failed", f"{source.name}: {exc}"


# ---------- page names ----------

def names_are_correct(files):
    """True when every page is named like 001.webp or 001-chapter2.webp, all with the same number of
    digits (at least 3). So page_1.webp, 1.webp and 01.webp are all wrong; a mix of 001 and 0001 too."""
    widths = set()
    for file in files:
        match = PAGE_RE.match(file.stem)
        if not match:
            return False
        widths.add(len(match.group(1)))
    return len(widths) <= 1 and min(widths, default=MIN_DIGITS) >= MIN_DIGITS


def plan_names(files):
    """[(file, new path)] that give every page a numbered name (001.webp, 002.webp, ...).

    Nothing to do ([]) when the names are already correct (see names_are_correct).
    Otherwise the whole folder is numbered in reading order. A chapter marker on a page
    (-chapter2) is kept on that same page.
    """
    if names_are_correct(files):
        return []

    width = max(MIN_DIGITS, len(str(len(files))))
    plan = []
    for number, file in enumerate(files, start=1):
        match = PAGE_RE.match(file.stem)
        chapter = int(match.group(2)) if match and match.group(2) else None
        new_name = page_name(number, width, file.suffix, chapter)
        if new_name != file.name:
            plan.append((file, file.with_name(new_name)))
    return plan


def rename_pages(plan):
    """Do the renames in two steps (old -> temporary -> new) so a new name can never
    clash with an old one. If anything fails, everything is put back."""
    staged = []   # (temporary, new, original)
    placed = []   # (new, temporary): already at the new name
    try:
        for i, (source, target) in enumerate(plan):
            temp = source.with_name(f"{i:06d}{RENAME_TAG}{source.suffix}")
            source.rename(temp)
            staged.append((temp, target, source))
        for temp, target, _source in staged:
            if target.exists():
                raise FileExistsError(f"{target.name} already exists")
            temp.rename(target)
            placed.append((target, temp))
    except BaseException:
        for target, temp in reversed(placed):
            try:
                target.rename(temp)
            except OSError:
                pass
        for temp, _target, source in staged:
            try:
                temp.rename(source)
            except OSError:
                pass
        raise


def fix_names(folder):
    """Give the pages of a folder numbered names. Returns (renamed count, error text or None)."""
    try:
        files = sorted((f for f in folder.iterdir()
                        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS), key=natural_key)
        plan = plan_names(files)
        if plan:
            rename_pages(plan)
        return len(plan), None
    except OSError as exc:
        return 0, str(exc)


# ---------- terminal output ----------

def fit(text):
    """Cut a line so it never wraps (a wrapped line breaks the progress bar)."""
    width = shutil.get_terminal_size().columns - 1
    return text if len(text) <= width else text[: width - 3] + "..."


def show_progress(index, total, key, done, count):
    """Redraw one line:  [3/120] [########------------] 8/20  Author/Chapter"""
    if count == 0:
        line = fit(f"[{index}/{total}] CHECKING  {key}")
    else:
        filled = BAR_WIDTH * done // count
        bar = "#" * filled + "-" * (BAR_WIDTH - filled)
        line = fit(f"[{index}/{total}] [{bar}] {done}/{count}  {key}")
    print(f"\r\033[K{line}", end="", flush=True)


def show_final(color, text):
    """Replace the current progress line with a finished line."""
    print(f"\r\033[K{color}{fit(text)}{RESET}")


def convert_folder(folder, label, on_progress=None, rename=True):
    """Make every image directly inside `folder` a .webp with a numbered name.

    For each folder, two things in this order:
      1. type:   images that are not .webp yet are converted (an existing .webp is left alone)
      2. naming: if the pages are not already named 001.webp, 002.webp, ... they are renamed
                 (this runs even when every image was already .webp)
                 (rename=False skips this, used for the images sitting in an author folder)

    Returns (converted, skipped, failed, renamed, issues). `issues` is a list of
    (color, text) lines for the caller to print once the progress bar is done.
    on_progress(done, total) is called before the first image and after each one.
    """
    converted = skipped = failed = renamed = 0
    issues = []

    try:
        files = sorted((f for f in folder.iterdir() if f.is_file()), key=natural_key)
    except OSError as exc:
        return 0, 0, 1, 0, [(RED, f"    [FAILED] {label}: {exc}")]

    todo = []
    for file in files:
        # Leftover from an interrupted run: remove it.
        if TEMP_TAG in file.name:
            try:
                file.unlink()
            except OSError:
                pass
            continue

        # Only images that are not .webp yet need work.
        if (file.suffix.lower() in IMAGE_EXTENSIONS
                and file.suffix.lower() != TARGET_EXT):
            todo.append(file)

    if on_progress and todo:
        on_progress(0, len(todo))

    for number, file in enumerate(todo, start=1):
        status, message = convert_image_to_webp(file)

        if status == "converted":
            converted += 1
        elif status == "skipped":
            issues.append((YELLOW, f"    [SKIPPED] {message}"))
            skipped += 1
        elif status == "failed":
            issues.append((RED, f"    [FAILED] {message}"))
            failed += 1

        if on_progress:
            on_progress(number, len(todo))

    # Step 2: names. Done after the types, so a page that failed to convert is renamed too.
    if rename:
        renamed, error = fix_names(folder)
        if error:
            issues.append((RED, f"    [FAILED] {label}: could not rename pages ({error}). Nothing was renamed."))
            failed += 1

    return converted, skipped, failed, renamed, issues


class TerminalReport:
    """Prints what convert_library does. The web Admin page has its own version with the same methods."""

    def marker_removed(self, key):
        print(f"{YELLOW}[MARKER REMOVED] {key} (folder no longer exists){RESET}")

    def found(self, authors, chapters, removed):
        if removed:
            print()
        print(f"Found {authors} author folder(s), {chapters} chapter folder(s).\n")

    def author_image(self, name, count):
        print(f"{GREEN}[AUTHOR IMAGE] {name}: {count} converted{RESET}")

    def issue(self, color, text):
        print(f"{color}{text}{RESET}")

    def marked(self, index, total, key):
        print(f"{DIM}[{index}/{total}] SKIP    {fit(key)}  (already converted){RESET}")

    def progress(self, index, total, key, done, count):
        show_progress(index, total, key, done, count)

    def folder_done(self, index, total, key, converted, renamed, skipped, failed):
        if skipped or failed:
            show_final(YELLOW, f"[{index}/{total}] ISSUES  {key}: "
                               f"{converted} converted, {renamed} renamed, {skipped} skipped, {failed} failed")
        elif converted or renamed:
            show_final(GREEN, f"[{index}/{total}] DONE    {key}: {converted} converted, {renamed} renamed")
        else:
            show_final(DIM, f"[{index}/{total}] OK      {key}  (nothing to change)")


def convert_library(manga_root, report, totals):
    """Convert every image in the library to .webp and give pages numbered names, remembering finished folders.

    report is told about every step (see TerminalReport). totals (a Counter) is filled in along the way, so it is
    right even when the work is interrupted; finished folders are remembered in that case too.
    """
    author_folders = list_subfolders(manga_root)

    # Step 1: forget markers of folders that were deleted.
    markers = load_markers(manga_root)
    gone = [key for key in markers if not (manga_root / key).is_dir()]
    for key in gone:
        del markers[key]
        report.marker_removed(key)
    totals["markers_removed"] = len(gone)

    # Step 2: list every chapter folder first, so we can show "3/120".
    chapters = [
        (author, chapter)
        for author in author_folders
        for chapter in list_subfolders(author)
    ]
    total = len(chapters)
    report.found(len(author_folders), total, len(gone))

    try:
        # Images sitting directly in an author folder (the author thumbnail).
        for author in author_folders:
            c, s, f, _r, issues = convert_folder(author, author.name, rename=False)
            totals["converted"] += c
            totals["skipped"] += s
            totals["failed"] += f
            if c:
                report.author_image(author.name, c)
            for color, text in issues:
                report.issue(color, text)

        # Step 3: the chapter folders.
        for index, (author, chapter) in enumerate(chapters, start=1):
            key = chapter.relative_to(manga_root).as_posix()
            stamp = folder_stamp(chapter)

            # Marker matches and the folder has not changed: do not touch it.
            if stamp is not None and markers.get(key, {}).get("mtime") == stamp:
                totals["folders_marked"] += 1
                report.marked(index, total, key)
                continue

            report.progress(index, total, key, 0, 0)

            c, s, f, r, issues = convert_folder(
                chapter, key,
                on_progress=lambda done, count: report.progress(index, total, key, done, count),
            )
            totals["converted"] += c
            totals["skipped"] += s
            totals["failed"] += f
            totals["renamed"] += r

            if s or f:
                totals["folders_problem"] += 1
                markers.pop(key, None)  # check again next time
            elif c or r:
                totals["folders_converted"] += 1
            else:
                totals["folders_clean"] += 1

            report.folder_done(index, total, key, c, r, s, f)
            for color, text in issues:
                report.issue(color, text)

            if not (s or f):
                # Stamp taken AFTER converting, because renaming files changes it.
                markers[key] = {"mtime": folder_stamp(chapter)}
    finally:
        # Saved even if it is interrupted halfway.
        save_markers(manga_root, markers)


def convert_to_webp(manga_root):
    """The terminal screen: run convert_library and print a summary."""
    manga_root = Path(manga_root)
    print(f"\nScanning manga library: {manga_root}\n")

    totals = Counter()
    convert_library(manga_root, TerminalReport(), totals)

    print("\n" + "=" * 50)
    print("WebP conversion + naming summary")
    print("=" * 50)
    print(f"{GREEN}Images converted:        {totals['converted']}{RESET}")
    print(f"{GREEN}Images renamed:          {totals['renamed']}{RESET}")
    print(f"{YELLOW}Images skipped:          {totals['skipped']}{RESET}")
    print(f"{RED}Images failed:           {totals['failed']}{RESET}")
    print(f"Folders changed:         {totals['folders_converted']}")
    print(f"Folders with issues:     {totals['folders_problem']}")
    print(f"{DIM}Folders nothing to do:   {totals['folders_clean']}{RESET}")
    print(f"{DIM}Folders already marked:  {totals['folders_marked']}{RESET}")
    print(f"{DIM}Markers removed:         {totals['markers_removed']}{RESET}")

    input("\nPress Enter to return to the admin menu...")
