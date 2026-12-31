"""Is a manga on the site from an author who has a folder in the library?

The tags decide first: every manga in a list of the site has the numbers of its tags, and so has the meta.json of the manga
that are here. So nothing more has to be asked. A new upload often has no tag for its artist yet. Then its title decides, with
the same rule as for a downloaded zip.
"""
from collections import Counter

from core.zips.author_match import folder_for_names, names_in_title, normalize_name

KINDS = ("artist", "group")


def makers_in(meta):
  """{"artist": {number: name}, "group": {number: name}} of the tags of one meta.json."""
  found = {kind: {} for kind in KINDS}
  tags = (meta or {}).get("tags")
  for tag in tags if isinstance(tags, list) else []:
    if isinstance(tag, dict) and tag.get("type") in KINDS and type(tag.get("id")) is int and isinstance(tag.get("name"), str):
      found[tag["type"]][tag["id"]] = tag["name"]
  return found


class KnownAuthors:
  def __init__(self, library):
    """library: {author folder: [makers_in of each of their manga]}"""
    self._folders = list(library)
    self.tags = {folder.name: _belongs_to(folder.name, manga) for folder, manga in library.items()}      # folder name -> {number: (kind, name)}
    self._by_tag = {}
    for author, tags in self.tags.items():
      for number in tags:
        self._by_tag.setdefault(number, author)

  def of(self, tags, title):
    """The name of the author folder a manga of the site belongs to, or None. tags: the numbers of all its tags."""
    known = [self._by_tag[number] for number in tags if number in self._by_tag]
    if known:
      return min(known)                        # by two authors who both have a folder: always the same one
    folder = folder_for_names(names_in_title(title), self._folders)
    return folder.name if folder else None


def _belongs_to(name, manga):
  """The tags that stand for one author folder: {number: (kind, name)}"""
  for kind in KINDS:                           # the group only counts when no artist does
    count = Counter(number for makers in manga for number in makers[kind])
    names = {number: tag for makers in manga for number, tag in makers[kind].items()}
    # on most of the manga that have such a tag: who only helped once has other folders, or none
    tagged = sum(1 for makers in manga if makers[kind])
    most = [number for number, times in count.items() if times * 2 > tagged]
    same = [number for number in most if normalize_name(names[number]) == normalize_name(name)]
    if most:
      return {number: (kind, names[number]) for number in same or most}
  return {}
