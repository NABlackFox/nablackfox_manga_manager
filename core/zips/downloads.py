"""The zips in the download folders, and the author folders they go to."""
import re
import shutil

from core.zips.author_match import normalize_name

# What Windows does not allow in a folder name
FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)
MAX_NAME = 120


def list_downloaded_zips(source_folder):
  """Every nhentai*.zip in the download folder. Raises OSError when the folder cannot be read."""
  return [
      file for file in source_folder.iterdir()
      if file.is_file() and file.suffix.casefold() == ".zip" and file.name.casefold().startswith("nhentai")
  ]


def list_all_zips(folders):
  """(the zips of every folder, the folders that cannot be read).

  Zips are known by their name. When two folders have the same one, only the first counts; the other shows up once
  that one was moved.
  """
  found, missing = {}, []
  for folder in folders:
    try:
      for file in list_downloaded_zips(folder):
        found.setdefault(file.name.casefold(), file)
    except OSError:
      missing.append(folder)
  return list(found.values()), missing


def describe_folders(folders, missing):
  """For the screen: which folders are looked at."""
  return " and ".join(f"{folder} (cannot be read)" if folder in missing else str(folder) for folder in folders)


def move_zip(zip_file, author_folder):
  """Move one zip into an author folder, never over another file. Returns its new path."""
  destination = author_folder / zip_file.name
  if destination.exists():
    raise FileExistsError(f"Destination already exists: {destination}")
  shutil.move(str(zip_file), str(destination))
  return destination


def folder_name_problem(name):
  """Why this cannot be a folder name, or "" when it can. The name does not have to match any zip."""
  if not name:
    return "The folder name cannot be empty."
  if FORBIDDEN.search(name) or name[0] == "." or name[-1] == "." or RESERVED.fullmatch(name) or len(name) > MAX_NAME:
    return f'"{name}" cannot be used as a folder name.'
  return ""


def find_same_folder(library, name):
  """The author folder that already has this name (capitals and punctuation do not count), or None."""
  wanted = normalize_name(name)
  return next((f for f in library.iterdir() if f.is_dir() and normalize_name(f.name) == wanted), None)
