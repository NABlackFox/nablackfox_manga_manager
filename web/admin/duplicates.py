"""Admin page: manga that are in the library twice. Deleting one is /api/manga/delete, the same as in the library."""
from core.files import list_images
from core.manga.duplicates import find_duplicates
from web.library import meta as gallery_meta


def look(request):
  """Every group of duplicates with what helps to choose between them. Changes nothing."""
  return {"found": [{"rule": found.rule, "what": found.what, "manga": [_manga(folder) for folder in found.folders]}
                    for found in find_duplicates(request.root)]}


def _manga(folder):
  meta = gallery_meta.read(folder) or {}
  return {
      "author": folder.parent.name, "name": folder.name, "pages": len(list_images(folder)), "v": f"{folder.stat().st_mtime_ns:x}",
      "favorites": meta.get("favorites"), "galleries": len(meta.get("ids", [])) or 1,
      "languages": [tag["name"] for tag in meta.get("tags", []) if tag["type"] == "language"],
  }
