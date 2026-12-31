"""New manga by the authors who are in the library. The site cannot be asked for all of them at once, so every author is a search."""
from core.site.search import query_for


def who_to_ask(library):
  """([author], [author whose manga have no artist or group tag, so it is not known whom to ask for], how many searches).

  library: from core/owned.py. An author folder without manga is left out.
  """
  tags = library.authors.tags
  return ([author for author in library.newest if tags[author]], [author for author in library.newest if not tags[author]],
          sum(len(tags[author]) for author in library.newest))


def new_manga(search, library, zips, author, names, language):
  """({number: manga}, more): what this author made and is not here, from the newest 25. Raises SiteError or TooFast.

  Every manga gets "newer": it came after the newest one that is here. The older ones may have been left out on purpose.
  more: there are more newer ones than the 25.
  zips: the numbers that wait as a zip. names, language: see query_for. Asks slowly, what was asked already is remembered.
  """
  found, more = {}, False
  for number, (kind, name) in library.authors.tags[author].items():
    answer = search.page(query_for(name, kind, names, language), 1, slowly=True)
    # the site also finds longer names that begin the same, so the tag decides
    theirs = [manga for manga in answer["manga"] if number in manga["tags"]]
    found.update({manga["id"]: {**manga, "newer": manga["id"] > library.newest[author]} for manga in theirs
                  if manga["id"] not in library.ids and manga["id"] not in zips})
    more = more or answer["pages"] > 1 and min((manga["id"] for manga in answer["manga"]), default=0) > library.newest[author]
  return found, more
