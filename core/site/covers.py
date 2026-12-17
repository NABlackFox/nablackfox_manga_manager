"""The covers of found manga. They come from the picture servers of the site, which never get the API key.

Only kept in memory, never on the disk. Only covers of manga that a search found can be asked for, so nobody can make the
program fetch something else.
"""
import http.client
import io
import queue
import re
import threading
from collections import OrderedDict
from urllib.parse import urlsplit

from core.pictures import open_picture
from core.site.connection import OWN_HOST, SiteError, exchange

AT_ONCE = 4                         # connections that are kept open and used again
TRIES = 8                           # to open a connection, the site drops many
PAUSE_SECONDS = 0.5
READ_SECONDS = 10
MAX_COVER = 5 * 1024 * 1024
MAX_MEMORY = 100 * 1024 * 1024      # for all covers together, the oldest ones go first
MAX_KNOWN = 5000
PATH = re.compile(r"[\w-][\w./-]*", re.ASCII)
KINDS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif", "BMP": "image/bmp"}


def _kind(data):
  """The content type of a picture, or None when it is not one. The word of the server for it is not used."""
  try:
    with open_picture(io.BytesIO(data)) as picture:
      kind = KINDS.get(picture.format)
      picture.verify()
      return kind
  except Exception:                 # Pillow raises all sorts of errors for broken files
    return None


class Covers:
  def __init__(self, site):
    self._site = site
    self._lock = threading.Lock()
    self._servers = []
    self._paths = OrderedDict()     # gallery id -> path on the picture servers
    self._covers = OrderedDict()    # gallery id -> (bytes, content type)
    self._memory = 0
    self._places = queue.LifoQueue()       # the last one used comes first: its connection is most likely still open
    for number in range(AT_ONCE):
      self._places.put((number, None))     # (which server, its open connection)

  def know_servers(self):
    """Ask the site once where the covers are. Without an answer there are just no covers."""
    if self._servers:
      return
    try:
      found = self._site.get("/cdn").get("thumb_servers")
    except SiteError as error:
      if error.state in ("problem", "refused"):
        return
      raise
    except AttributeError:
      return
    hosts = [urlsplit(address) for address in found if isinstance(address, str)] if isinstance(found, list) else []
    self._servers = [host.netloc for host in hosts if host.scheme == "https" and OWN_HOST.fullmatch(host.netloc)]

  def remember(self, gallery_id, path):
    """Where the cover of a found manga is. Returns if it can be shown."""
    path = path.lstrip("/") if isinstance(path, str) else ""
    if not PATH.fullmatch(path) or ".." in path:
      return False
    with self._lock:
      self._paths[gallery_id] = path
      self._paths.move_to_end(gallery_id)
      while len(self._paths) > MAX_KNOWN:
        self._paths.popitem(last=False)
    return bool(self._servers)

  def get(self, gallery_id):
    """(bytes, content type). Raises LookupError when there is no cover."""
    with self._lock:
      if gallery_id in self._covers:
        self._covers.move_to_end(gallery_id)
        return self._covers[gallery_id]
      path = self._paths.get(gallery_id)
    if not path or not self._servers:
      raise LookupError
    place, connection = self._places.get()
    try:
      place, connection, cover = self._fetch(place, connection, path)
    finally:
      if connection and not self._site.connected:
        connection.close()
        connection = None
      self._places.put((place, connection))
    if cover is None:
      raise LookupError
    self._keep(gallery_id, cover)
    return cover

  def close_idle(self):
    """After Disconnect: close what is not in use. A connection in use is closed by get()."""
    idle = []
    try:
      while True:
        idle.append(self._places.get_nowait())
    except queue.Empty:
      pass
    for place, connection in idle:
      if connection:
        connection.close()
      self._places.put((place, None))

  def _fetch(self, place, connection, path):
    """(place, connection, cover or None). A connection that broke is tried again, at the next server."""
    number = 0
    while self._site.connected:
      if connection is None:
        number += 1
        if number > TRIES or number > 1 and self._pause():
          break
      try:
        connection, answer = exchange(connection, self._servers[place % len(self._servers)], "/" + path, {}, MAX_COVER,
                                      lambda: self._site.connected, READ_SECONDS)
      except (OSError, http.client.HTTPException):
        connection, place = None, place + 1
        continue
      except SiteError:                        # disconnected, or far too big
        return place, None, None
      if answer.status == 429:
        self._site.must_wait(answer.wait)
      kind = _kind(answer.body) if answer.status == 200 else None
      return place, connection, (answer.body, kind) if kind else None
    return place, connection, None

  def _pause(self):
    """Wait a moment. Returns True when the user disconnected."""
    threading.Event().wait(PAUSE_SECONDS)
    return not self._site.connected

  def _keep(self, gallery_id, cover):
    with self._lock:
      if gallery_id in self._covers:
        return
      self._covers[gallery_id] = cover
      self._memory += len(cover[0])
      while self._memory > MAX_MEMORY:
        _, (data, _) = self._covers.popitem(last=False)
        self._memory -= len(data)
