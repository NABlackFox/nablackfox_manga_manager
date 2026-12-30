"""Which author does a downloaded zip belong to? Worked out from the file name."""
import re
from functools import lru_cache


@lru_cache(maxsize=20000)
def normalize_name(name):
  """The form in which names are compared: capitals and punctuation do not count."""
  folded = name.casefold()
  # A name without any a-z or 0-9 (fully Japanese) is compared as a whole, or all of those would look the same.
  return " ".join(re.findall(r"[a-z0-9]+", folded) or folded.split())


def names_in_title(title):
  """The names in the [ ] a title starts with: [group], or [group, artist] for "[Group (Artist)]". Empty without one.

  An event in ( ) may stand before it: "(C94) [micro page (Kuromotokun)] ..."
  """
  match = re.match(r"(?:\([^)]*\)\s*)*\[([^\]]+)\]", title)
  if not match:
    return []
  group = match.group(1).strip()
  artist = re.search(r"\(([^()]*)\)", group)
  if not artist:
    return [group]
  return [name for name in (group[:artist.start()].strip(), artist.group(1).strip()) if name]


def author_names(zip_name):
  """The names in the title of a zip name, see names_in_title. Empty without one.

    nhentai-325605 - (C94) [micro page (Kuromotokun)] ...     ->  ["micro page", "Kuromotokun"]
    nhentai-430708 - [Kuromotokun] ...                        ->  ["Kuromotokun"]
    nhentai-516648.zip                                        ->  []
  """
  start = re.match(r"nhentai-\d+\s*-\s*", zip_name, re.IGNORECASE)
  return names_in_title(zip_name[start.end():]) if start else []


def find_author_folder(zip_name, author_folders):
  """The author folder for a zip, or None. See folder_for_names."""
  return folder_for_names(author_names(zip_name), author_folders)


def folder_for_names(names, author_folders):
  """The author folder for the names from a title, or None.

  The first name has to be the same. The second one may also start with the folder name, as whole words: the folder
  "Edogawa" takes a zip of "Edogawa Nitro King". When more folders fit, the longest name wins.
  """
  for position, name in enumerate(names):
    wanted, fitting = normalize_name(name), []
    for folder in author_folders:
      have = normalize_name(folder.name)
      if have and (have == wanted or (position > 0 and wanted.startswith(have + " "))):
        fitting.append(folder)
    if fitting:
      return max(fitting, key=lambda folder: len(normalize_name(folder.name)))
  return None


def group_by_author(zip_files):
  """Put the zips of one author together: [(names, [zips])].

  A zip without an author in its name is a group of its own, because each can be another author. Those come last and
  have no names.
  """
  named, unnamed = {}, []
  for zip_file in zip_files:
    names = author_names(zip_file.name)
    if names:
      key = tuple(normalize_name(name) for name in names)
      named.setdefault(key, (names, []))[1].append(zip_file)
    else:
      unnamed.append(([], [zip_file]))
  return [*named.values(), *unnamed]
