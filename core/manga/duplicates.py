"""Find manga that are in the library twice. Changes nothing: which one goes is for the user to decide.

Two rules:
- "number": the same gallery number is in more than one folder, also as a chapter of a merged manga;
- "title":  the same title in the folder of one author, unless the languages are known and differ.
"""
import re
from collections import namedtuple

from core import gallery_meta
from core.files import list_images, list_subfolders

# rule: "number" or "title". what: the numbers that are there twice, or the title. folders: the manga
Duplicates = namedtuple("Duplicates", "rule what folders")
NOT_A_LANGUAGE = {"translated", "rewrite", "speechless", "text cleaned"}      # tags of this kind that say something else


def find_duplicates(root):
  """[Duplicates], the ones with the same number first."""
  library = []                                 # [(author, folder, ids, meta)]
  for author in list_subfolders(root):
    for folder in list_subfolders(author):
      meta = gallery_meta.read(folder)
      library.append((author, folder, gallery_meta.ids_of(folder, meta), meta))
  has_pages = {}

  def with_pages(folders):
    """An empty folder is no manga. Only looked at when it matters, because it reads the whole folder."""
    for folder in folders:
      if folder not in has_pages:
        has_pages[folder] = bool(list_images(folder))
    return [folder for folder in folders if has_pages[folder]]

  found = []
  for what, folders in _same_number([(folder, ids) for _author, folder, ids, _meta in library]):
    folders = with_pages(folders)
    if len(folders) > 1:
      found.append(Duplicates("number", what, folders))
  together = [set(one.folders) for one in found]
  for what, folders in _same_title(library):
    folders = with_pages(folders)
    if len(folders) > 1 and not any(set(folders) <= others for others in together):      # shown already
      found.append(Duplicates("title", what, folders))
  return found


def _same_number(library):
  """[([number], [folder])]. A merged manga and the folders of two of its chapters are one entry, not two."""
  groups = {}                                  # gallery number -> the group it is in: ({number: how often}, [folder])
  for folder, ids in library:
    ids = [number for number in ids if number]
    old = {id(groups[number]): groups[number] for number in ids if number in groups}
    count, folders = {}, []
    for old_count, old_folders in old.values():
      count.update(old_count)
      folders += old_folders
    for number in ids:
      count[number] = count.get(number, 0) + 1
    folders.append(folder)
    group = count, folders
    for number in count:
      groups[number] = group
  unique = {id(group): group for group in groups.values()}
  return [(sorted(number for number, times in count.items() if times > 1), folders) for count, folders in unique.values() if len(folders) > 1]


def _same_title(library):
  """[(title, [folder])]"""
  groups = {}                                  # (author, title in the form it is compared) -> [(title, languages, folder)]
  for author, folder, _ids, meta in library:
    title = plain_title(_title(folder, meta))
    key = " ".join(re.findall(r"\w+", title.casefold()))
    if key:
      groups.setdefault((author, key), []).append((title, _languages(meta), folder))
  for same in groups.values():
    if len(same) < 2:
      continue
    languages = {language for _title_, known, _folder in same for language in known}
    seen = []
    for language in sorted(languages) or [None]:       # a manga that does not say its language can be any of them
      folders = [folder for _title_, known, folder in same if not known or language in known]
      if len(folders) > 1 and folders not in seen:
        seen.append(folders)
        yield same[0][0], folders


def _title(folder, meta):
  titles = (meta or {}).get("title")
  titles = titles if isinstance(titles, dict) else {"english": titles}
  for title in (titles.get("english"), titles.get("japanese"), titles.get("pretty")):
    if isinstance(title, str) and title.strip():
      return title
  name = re.sub(r"\s*Chapters\s+1-\d+\s*$", "", folder.name)
  return re.sub(r"^(?:nhentai-\d+\s*-?|\[[^\]]*\]\s+\d{1,8}\s)", "", name, flags=re.IGNORECASE)      # "nhentai-5 - ..." or "[Author] 5 ..."


def plain_title(title):
  """Without the [author], the {remarks}, and the (event) at the start.

  Another ( ) only goes when there is no number in it: "(Part 2)" is not the same manga as "(Part 1)".
  """
  title = re.sub(r"\[[^\]]*\]|\{[^}]*\}", " ", title)
  title = re.sub(r"^\s*(?:\([^)]*\)\s*)+", " ", title)
  title = re.sub(r"\([^)\d]*\)", " ", title)
  return " ".join(title.split())


def _languages(meta):
  tags = (meta or {}).get("tags")
  return {tag["name"].casefold() for tag in (tags if isinstance(tags, list) else [])
          if isinstance(tag, dict) and tag.get("type") == "language" and isinstance(tag.get("name"), str)} - NOT_A_LANGUAGE
