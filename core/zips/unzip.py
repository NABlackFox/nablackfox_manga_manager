"""Check a downloaded zip, unzip it into its own folder, then delete the zip.

A zip is only unzipped when it holds nothing but page pictures and one valid meta.json. It is only deleted when every
picture could be opened completely.
"""
import json
import re
import shutil
import stat
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

from PIL import Image

from core import gallery_meta
from core.files import IMAGE_EXTENSIONS, is_inside, natural_key
from core.pictures import open_picture
from core.zips.downloads import FORBIDDEN, RESERVED

# How a real image file starts. The extension is NOT trusted either way: sites often save a JPEG or WebP
# under a .png name, which is harmless. What matters is that the bytes are an image and not something else.
IMAGE_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"GIF87a", b"GIF89a", b"BM")
IGNORED = {"thumbs.db", ".ds_store", "desktop.ini"}      # harmless junk some tools add: skipped, not extracted
MAX_FILES = 5000
MAX_FILE_BYTES = 100 * 1024 ** 2
MAX_TOTAL_BYTES = 4 * 1024 ** 3
MAX_META_BYTES = 2 * 1024 ** 2
MAX_PIXELS = Image.MAX_IMAGE_PIXELS              # about 89 million. A tiny file can claim more and fill the memory
TOO_MANY_PIXELS = "has an absurd number of pixels"
MAX_REASON = 300
WORKERS = 4                                      # pictures checked at the same time


class UnsafeZip(ValueError):
  """The zip is not a plain manga zip. Nothing was unzipped and the zip is kept.

  The reason often names a file of the zip. Such a name can hold codes that clear or fake text in the terminal, so
  only characters that can be shown are kept.
  """

  def __init__(self, reason):
    super().__init__("".join(c if c.isprintable() else "?" for c in reason[:MAX_REASON]))


def looks_like_image(head):
  return head.startswith(IMAGE_SIGNATURES) or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def _meta_problem(raw, zip_stem):
  """Why this meta.json looks wrong, or None. Checks shape and that it belongs to this zip's gallery."""
  try:
    meta = json.loads(raw.decode("utf-8-sig"))
  except (ValueError, RecursionError):       # RecursionError: thousands of lists inside each other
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
  ids = gallery_meta.ids_in(meta)
  if not ids and not (title or tags):
    return "meta.json holds no gallery information"
  named = re.match(r"nhentai-(\d+)\b", zip_stem, re.IGNORECASE)
  if named and ids and int(named.group(1)) not in ids:
    return f"meta.json is for gallery {ids[0]}, but the zip is named for {named.group(1)}"
  return None


def _places(entries):
  """[(entry, the parts of its path in the manga folder)]. One folder around everything is left out."""
  paths = [PurePosixPath(entry.filename).parts for entry in entries]
  one_folder = len({parts[0] for parts in paths}) == 1 and all(len(parts) > 1 for parts in paths)
  return [(entry, parts[1:] if one_folder else parts) for entry, parts in zip(entries, paths)]


def _check_places(places):
  """Refuse names that mean something else to Windows than what they look like, and two files with one name."""
  seen = set()
  for info, parts in places:
    for part in parts:
      # "Z:" is another drive, "a.txt:b.png" hides b.png inside a.txt, "CON" is a device, and "001. " becomes "001"
      if FORBIDDEN.search(part) or RESERVED.fullmatch(part) or part[-1] in " .":
        raise UnsafeZip(f"{info.filename} has a name that is not safe in Windows")
    key = tuple(part.lower() for part in parts)          # capitals do not count in Windows
    if key in seen:
      raise UnsafeZip(f"it holds two files named {info.filename}")
    seen.add(key)


def check_zip(zf, zip_stem):
  """Look inside an open zip before anything is written. Raises UnsafeZip with a short reason.

  Returns what to extract: [(entry, the parts of its path in the manga folder)].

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
  places = _places(wanted)
  _check_places(places)
  return places


def find_new_zips(folder):
  """(zips in an author folder that still have to be unzipped, how many are unzipped already)."""
  try:
    zips = sorted((f for f in folder.iterdir() if f.is_file() and f.suffix.lower() == ".zip"), key=natural_key)
  except OSError:
    return [], 0
  new = [file for file in zips if not (folder / file.stem).exists()]
  return new, len(zips) - len(new)


def _extract(zf, places, output_folder):
  """Write the files that check_zip approved into output_folder."""
  output_folder.mkdir(parents=True, exist_ok=True)
  for info, parts in places:
    target = output_folder.joinpath(*parts)
    if not is_inside(target, output_folder):             # check_zip refuses these already. This is the second lock
      raise UnsafeZip(f"{info.filename} has a path that points outside its own folder")
    target.parent.mkdir(parents=True, exist_ok=True)
    with zf.open(info) as source, open(target, "xb") as destination:         # x: never write over an existing file
      # a zip can lie about its sizes: never write more than it declared
      written = 0
      while chunk := source.read(1024 * 1024):
        written += len(chunk)
        if written > info.file_size:
          raise UnsafeZip(f"{info.filename} is bigger than the zip said")
        destination.write(chunk)


def _picture_problem(file):
  """Why this picture cannot be used, or None. Opens it completely, so a download that was cut off is noticed too."""
  try:
    with open_picture(file) as image:
      if image.width * image.height > MAX_PIXELS:
        return TOO_MANY_PIXELS
      image.load()
  except Image.DecompressionBombError:     # far over the limit: Pillow refuses by itself
    return TOO_MANY_PIXELS
  except Exception:                        # Pillow has many kinds of errors for a broken file
    return "is broken or incomplete"
  return None


def _check_pictures(places, output_folder):
  """Open every unzipped picture. Raises UnsafeZip at the first one that is not good."""
  names = ["/".join(parts) for _entry, parts in places if PurePosixPath(parts[-1]).suffix.lower() in IMAGE_EXTENSIONS]
  pool = ThreadPoolExecutor(WORKERS)
  try:
    for name, problem in zip(names, pool.map(_picture_problem, [output_folder / name for name in names])):
      if problem:
        raise UnsafeZip(f"{name} {problem}")
  finally:
    pool.shutdown(cancel_futures=True)     # waits for the pictures that are open right now, so the folder can be removed


def unzip_one(zip_file, output_folder):
  """Check a zip, unzip it into output_folder, check the pictures, then delete the zip.

  When anything goes wrong the zip is left alone and the half-made folder is removed.
  """
  try:
    with zipfile.ZipFile(zip_file) as zf:
      places = check_zip(zf, zip_file.stem)
      _extract(zf, places, output_folder)
    _check_pictures(places, output_folder)
  except BaseException:
    shutil.rmtree(output_folder, ignore_errors=True)
    raise
  zip_file.unlink()


def unzip_all(zip_files):
  """Unzip every zip next to itself, one by one. Yields (zip, status, error) after each one.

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
