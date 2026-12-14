import json
import re
import shutil
import stat
import zipfile
from pathlib import PurePosixPath
from terminal.shared.utils import DIM, GREEN, RED, RESET, YELLOW, natural_key
from terminal.author_menu.shared import merged_meta

# What a manga zip may hold: page images and one meta.json. Anything else means it is not what we expect.
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
# How a real image file starts. The extension is NOT trusted either way: sites often save a JPEG or WebP
# under a .png name, which is harmless. What matters is that the bytes are an image and not something else.
IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a", b"BM")


def looks_like_image(head):
  return head.startswith(IMAGE_SIGNATURES) or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


IGNORED = {"thumbs.db", ".ds_store", "desktop.ini"}      # harmless junk some tools add: skipped, not extracted
MAX_FILES = 5000
MAX_FILE_BYTES = 100 * 1024 ** 2
MAX_TOTAL_BYTES = 4 * 1024 ** 3
MAX_META_BYTES = 2 * 1024 ** 2


class UnsafeZip(ValueError):
  """The zip is not a plain manga zip. Nothing was unzipped and the zip is kept."""


def _meta_problem(raw, zip_stem):
  """Why this meta.json looks wrong, or None. Checks shape and that it belongs to this zip's gallery."""
  try:
    meta = json.loads(raw.decode("utf-8-sig"))
  except (UnicodeDecodeError, ValueError):
    return "meta.json is not valid JSON"
  if not isinstance(meta, dict):
    return "meta.json is not a JSON object"
  title = meta.get("title")
  if title is not None and not isinstance(title, (str, dict)):
    return "meta.json has a title of the wrong kind"
  if isinstance(title, dict) and any(v is not None and not isinstance(v, str) for v in title.values()):
    return "meta.json has a title of the wrong kind"
  tags = meta.get("tags")
  if tags is not None and not isinstance(tags, list):
    return "meta.json has tags of the wrong kind"
  if isinstance(tags, list) and any(not isinstance(t, (dict, str)) for t in tags):
    return "meta.json has tags of the wrong kind"
  ids = merged_meta.ids_in(meta)
  if not ids and not (title or tags):
    return "meta.json holds no gallery information"
  named = re.match(r"nhentai-(\d+)\b", zip_stem, re.IGNORECASE)
  if named and ids and int(named.group(1)) not in ids:
    return f"meta.json is for gallery {ids[0]}, but the zip is named for {named.group(1)}"
  return None


def check_zip(zf, zip_stem):
  """Look inside an open zip before anything is written. Raises UnsafeZip with a short reason; returns the entries to extract.

  Only names, sizes and the first bytes of each file are read here.
  """
  infos = [i for i in zf.infolist() if i.filename.strip("/")]
  if not infos:
    raise UnsafeZip("the zip is empty")
  if len(infos) > MAX_FILES:
    raise UnsafeZip(f"it holds {len(infos)} files")
  wanted, images, metas, total = [], 0, [], 0
  for info in infos:
    name = info.filename
    parts = PurePosixPath(name.replace("\\", "/")).parts
    if ".." in parts or "\\" in name or PurePosixPath(name).is_absolute() or (parts and ":" in parts[0]):
      raise UnsafeZip(f"{name} has a path that points outside its own folder")
    if info.is_dir():
      continue
    if stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK:
      raise UnsafeZip(f"{name} is a link, not a file")
    if info.flag_bits & 0x1:
      raise UnsafeZip("it is password protected")
    base = parts[-1]
    if base.lower() in IGNORED:
      continue
    ext = PurePosixPath(base).suffix.lower()
    if base.lower() == "meta.json":
      if info.file_size > MAX_META_BYTES:
        raise UnsafeZip("meta.json is far too big")
      metas.append(info)
    elif ext in IMAGE_EXTENSIONS:
      if info.file_size > MAX_FILE_BYTES:
        raise UnsafeZip(f"{name} is {info.file_size / 1024 ** 2:.0f} MB")
      with zf.open(info) as source:
        head = source.read(12)
      if not looks_like_image(head):
        raise UnsafeZip(f"{name} is not an image (it only has an image's name)")
      images += 1
    else:
      raise UnsafeZip(f"it contains {base}, which is not a page image or meta.json")
    total += info.file_size
    wanted.append(info)
  if total > MAX_TOTAL_BYTES:
    raise UnsafeZip(f"it would unzip to {total / 1024 ** 3:.1f} GB")
  if images == 0:
    raise UnsafeZip("it has no page images")
  if len(metas) > 1:
    raise UnsafeZip("it has more than one meta.json")
  if metas:
    with zf.open(metas[0]) as source:
      problem = _meta_problem(source.read(MAX_META_BYTES + 1), zip_stem)
    if problem:
      raise UnsafeZip(problem)
  return wanted


def list_zips(folder):
  """Return the zip files in a folder, sorted by the number in the name."""
  try:
    zips = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() == ".zip"]
  except OSError:
    return []
  zips.sort(key=natural_key)
  return zips

def find_new_zips(folder):
  """Return (zips still to unzip, number already unzipped)."""
  zips = list_zips(folder)
  to_unzip = [z for z in zips if not (folder / z.stem).exists()]
  return to_unzip, len(zips) - len(to_unzip)

def extract_flat(zf, output_folder, infos=None):
  """Extract an open zip into output_folder (only `infos` when given: the entries check_zip approved)."""
  infos = infos if infos is not None else [i for i in zf.infolist() if i.filename.strip("/")]
  all_parts = [PurePosixPath(i.filename).parts for i in infos]

  if any(".." in parts or PurePosixPath(i.filename).is_absolute()
         for parts, i in zip(all_parts, infos)):
    raise ValueError("zip contains an unsafe path")

  roots = {parts[0] for parts in all_parts}
  has_top_level_file = any(
      len(parts) == 1 and not i.is_dir() for parts, i in zip(all_parts, infos)
  )
  skip = 1 if len(roots) == 1 and not has_top_level_file else 0

  output_folder.mkdir(parents=True, exist_ok=True)
  for info, parts in zip(infos, all_parts):
    parts = parts[skip:]
    if not parts:
      continue
    target = output_folder.joinpath(*parts)
    if info.is_dir():
      target.mkdir(parents=True, exist_ok=True)
      continue
    target.parent.mkdir(parents=True, exist_ok=True)
    with zf.open(info) as source, open(target, "wb") as destination:
      # a zip can lie about its sizes: never write more than it declared
      written = 0
      while chunk := source.read(1024 * 1024):
        written += len(chunk)
        if written > info.file_size:
          raise UnsafeZip(f"{info.filename} is bigger than the zip said")
        destination.write(chunk)

def unzip_one(zip_file, output_folder):
  """Check a zip, unzip it into its own folder (meta.json stays: the reader and the downloader use it), then delete the zip.

  A zip that fails the check is left alone (and any half-made folder removed).
  """
  try:
    with zipfile.ZipFile(zip_file) as zf:
      extract_flat(zf, output_folder, check_zip(zf, zip_file.stem))
  except BaseException:
    shutil.rmtree(output_folder, ignore_errors=True)
    raise
  zip_file.unlink()

def unzip_zips(folder, zips):
  """Unzip each zip into its own folder inside `folder`, one by one."""
  for number, zip_file in enumerate(zips, start=1):
    try:
      unzip_one(zip_file, folder / zip_file.stem)
      error = None
    except Exception as exc:
      error = exc
    yield number, zip_file, error


def unzip_moved(zip_files):
  """Unzip zips that already sit in their author folders, one by one. Yields (zip, status, error).

  status: "ok", "failed" (the zip is kept as it is) or "skipped" (a folder with its name already exists).
  """
  for zip_file in zip_files:
    target = zip_file.parent / zip_file.stem
    if target.exists():
      yield zip_file, "skipped", None
      continue
    try:
      unzip_one(zip_file, target)
    except Exception as exc:
      yield zip_file, "failed", exc
    else:
      yield zip_file, "ok", None


def auto_unzip(zip_files, indent="  "):
  """Unzip the zips that were just moved into their author folders, and print one line for each.

  Used by both Grab zip functions. Only these zips are touched (not other zips waiting in the folder).
  A zip that fails the safety check is kept as it is, so the Manager's Unzip manga can show it again.
  Returns (unzipped, failed).
  """
  zip_files = list(zip_files)
  if not zip_files:
    return 0, 0
  print(f"\n{indent}Unzipping...\n")
  done = failed = 0
  for zip_file, status, error in unzip_moved(zip_files):
    if status == "skipped":
      print(f"{indent}{YELLOW}[SKIPPED]{RESET} {zip_file.name} {DIM}(a folder with this name already exists){RESET}")
    elif status == "ok":
      print(f"{indent}{GREEN}[UNZIPPED]{RESET} {zip_file.name}")
      done += 1
    else:
      print(f"{indent}{RED}[NOT UNZIPPED]{RESET} {zip_file.name} ({error})")
      failed += 1
  print(f"\n{indent}{GREEN}Unzipped: {done}{RESET}  {RED}Failed: {failed}{RESET}")
  if failed:
    print(f"{indent}{DIM}Failed zips stay in the author folder, untouched. Look at them before trying Unzip manga again.{RESET}")
  return done, failed
