"""Names of tags that start with what was typed. Every one comes directly from the site and none is remembered, the user wants it so."""
from core.site.connection import SiteError
from core.site.search import clean_words, whole_number

PER_MINUTE = 20                     # the site allows 30. Counted apart from the searches, so typing never uses those up
HOW_MANY = 10
SHORTEST = 2                        # letters
TAG_KINDS = ("tag", "artist", "group", "parody", "character", "category", "language")


class Suggest:
  def __init__(self, site, pace):
    self._site, self._pace = site, pace

  def tags(self, text, kind=None):
    """[{"kind", "name", "count": how many manga have it}]. kind: one of TAG_KINDS, None looks at all. Raises SiteError or TooFast."""
    text = clean_words(text)
    if len(text) < SHORTEST:
      return []
    if not self._site.connected:
      raise SiteError(self._site.view()["state"])
    self._pace.count()
    raw = self._site.post("/tags/search", body={"type": kind, "query": text, "limit": HOW_MANY})
    if not isinstance(raw, list):
      raise SiteError("problem")
    return [tag for tag in map(_tag, raw[:HOW_MANY]) if tag]


def _tag(item):
  if not isinstance(item, dict) or item.get("type") not in TAG_KINDS or not isinstance(item.get("name"), str):
    return None
  name = clean_words(item["name"])
  return {"kind": item["type"], "name": name, "count": whole_number(item.get("count"))} if name else None
