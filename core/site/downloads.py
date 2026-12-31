"""Downloading zips, two at a time, into one folder. The zip servers never get the API key.

A zip is written under a name of our own (PART) and only gets its real name after it was checked. So everything that ends
in .zip is whole, and what is left behind after a crash can be told apart and is deleted at the next start.

The list is only kept in memory. A download that broke is thrown away and waits for "Try again", on purpose.
"""
import http.client
import io
import math
import os
import re
import shutil
import ssl
import threading
import time
import uuid
import zipfile
from collections import OrderedDict
from urllib.parse import urlsplit

from core.site import connection as net
from core.site.connection import OWN_HOST, USER_AGENT, SiteError
from core.zips.downloads import FORBIDDEN
from core.zips.unzip import UnsafeZip, check_zip

AT_ONCE = 2
LINKS = 5                           # the site hands out so many download links ...
LINKS_SECONDS = 5 * 60              # ... in this time (its changelog, https://nhentai.net/api/v2/changelog, 2026-05-01)
TRIES = 8                           # to open a connection, the site drops many. A download that broke in the middle is not tried again
PAUSE_SECONDS = 0.5
READ_SECONDS = 30                   # without any new data
LOOK_SECONDS = 0.3                  # how often a waiting download looks if it was stopped
CHUNK = 1024 * 1024
MAX_ZIP = 2 * 1024 ** 3
MAX_TITLE = 120                     # in the file name, Windows does not like long paths
MAX_KNOWN = 20000                   # found manga. New manga from 800 authors can be as many
MAX_JOBS = 500
PART = re.compile(r"nhentai-\d+-[0-9a-f]{32}\.unfinished")

# Why the waiting ones wait: "" (they do not), or
# "stop" the user, "busy" too many requests, "dropped" the connection broke, "off" not connected, "problem" see the failed one


class _Back(Exception):
  """This one goes back to waiting, and the waiting ones pause."""

  def __init__(self, pause):
    super().__init__(pause)
    self.pause = pause


class _Failed(Exception):
  def __init__(self, why, pause=""):
    super().__init__(why)
    self.why, self.pause = why, pause


class _Reader(io.RawIOBase):
  """Reads from a connection, but gives up soon after stop is set. Closing a socket from outside does not wake up a
  thread that waits for data in Windows."""

  def __init__(self, sock, stop):
    self._sock, self._stop = sock, stop
    self._hold = sock.makefile("rb", buffering=0)        # keeps the socket open as long as this is
    sock.settimeout(LOOK_SECONDS)

  def readable(self):
    return True

  def readinto(self, buffer):
    end = time.monotonic() + READ_SECONDS
    while not self._stop.is_set() and time.monotonic() < end:
      try:
        return self._sock.recv_into(buffer)
      except TimeoutError:
        pass
    raise TimeoutError

  def close(self):
    if not self.closed:
      self._hold.close()
    super().close()


class _Watched:
  """What http.client needs of a socket to read an answer, with a _Reader in it."""

  def __init__(self, sock, stop):
    self._sock, self._stop = sock, stop

  def makefile(self, _mode):
    return io.BufferedReader(_Reader(self._sock, self._stop))


class _Job:
  def __init__(self, gallery_id, title):
    self.id, self.title = gallery_id, title
    self.reset()

  def reset(self, state="waiting", why=""):
    self.state, self.why = state, why          # state: waiting, running, saved, failed
    self.done = self.total = 0
    self.held_until = None                     # running, but the speed limit holds it back until then
    self.stop = None                           # the Event of the thread that works on it


def file_name(gallery_id, title):
  """nhentai-<id> - <title>.zip: the number and the [author] in it are how the zip finds its place later."""
  title = "".join(c for c in FORBIDDEN.sub("", title) if c.isprintable())
  title = " ".join(title.split())[:MAX_TITLE].strip(" .")
  return f"nhentai-{gallery_id} - {title}.zip" if title else f"nhentai-{gallery_id}.zip"


class Downloads:
  def __init__(self, site, folder):
    self.folder = folder
    self._site = site
    self._changed = threading.Condition()      # also the lock for everything below
    self._known = OrderedDict()                # gallery id -> title, from the searches
    self._jobs = OrderedDict()                 # gallery id -> _Job, in their order
    self._links = []                           # when the last links were handed out, one [time] each
    self._threads = set()
    self._pause = ""
    self._closed = False
    self._delete_unfinished()

  # ---------- what the page uses ----------

  def remember(self, gallery_id, title):
    """Only manga that a search found can be downloaded."""
    with self._changed:
      self._known[gallery_id] = title
      self._known.move_to_end(gallery_id)
      while len(self._known) > MAX_KNOWN:
        self._known.popitem(last=False)

  def view(self):
    """held: for a running one that waits for the speed limit, in how many seconds the next link is allowed. Else 0."""
    with self._changed:
      now = time.monotonic()
      return {"pause": self._pause, "jobs": [
          {"id": job.id, "title": job.title, "state": job.state, "why": job.why, "done": job.done, "total": job.total,
           "held": max(1, math.ceil(job.held_until - now)) if job.held_until else 0}
          for job in self._jobs.values()]}

  def add(self, ids):
    """Put manga at the end of the list. Returns False when a search did not find one of them, or when there are too many."""
    with self._changed:
      new = [i for i in dict.fromkeys(ids) if i not in self._jobs or self._jobs[i].state in ("saved", "failed")]
      if any(i not in self._known for i in new) or len(self._jobs) + len(new) > MAX_JOBS:
        return False
      self._nothing_waits()
      for gallery_id in new:
        self._jobs.pop(gallery_id, None)
        self._jobs[gallery_id] = _Job(gallery_id, self._known[gallery_id])
      self._go_on()
    return True

  def retry(self, gallery_id):
    with self._changed:
      job = self._jobs.get(gallery_id)
      if job and job.state == "failed":
        self._nothing_waits()
        job.reset()
        self._jobs.move_to_end(gallery_id)
        self._go_on()

  def stop(self, why="stop"):
    """At once, also the running ones. They go back to waiting and keep their place."""
    with self._changed:
      for job in self._jobs.values():
        if job.state == "running":
          job.stop.set()
          job.reset()
      if any(job.state == "waiting" for job in self._jobs.values()):
        self._pause = why
      self._changed.notify_all()

  def resume(self):
    with self._changed:
      self._pause = ""
      self._go_on()

  def clear(self, state):
    """Take the saved or the failed ones off the list. No file is touched."""
    with self._changed:
      for gallery_id in [i for i, job in self._jobs.items() if job.state == state]:
        del self._jobs[gallery_id]

  def close(self):
    """Before the program ends: stop, and give the threads a moment to delete their unfinished files."""
    with self._changed:
      self._closed = True
      threads = list(self._threads)
    self.stop()
    end = time.monotonic() + net.TRY_SECONDS + 3
    for thread in threads:
      thread.join(max(0, end - time.monotonic()))

  # ---------- who is next (all of it inside the lock) ----------

  def _nothing_waits(self):
    """A pause is about the ones that wait. Without any, it is over."""
    if not any(job.state == "waiting" for job in self._jobs.values()):
      self._pause = ""

  def _go_on(self):
    for job in self._jobs.values():
      if self._closed or self._pause or len(self._threads) >= AT_ONCE:
        return
      if job.state == "waiting":
        job.state, job.stop = "running", threading.Event()
        thread = threading.Thread(target=self._work, args=(job, job.stop), daemon=True)
        self._threads.add(thread)
        thread.start()

  def _work(self, job, stop):
    state, why, pause = "saved", "", ""
    try:
      why = self._download(job, stop)
    except _Back as back:
      state, pause = "waiting", back.pause
    except _Failed as failed:
      state, why, pause = "failed", failed.why, failed.pause
    except Exception:                          # the text of an error could repeat an address of the site
      state, why = "failed", "Something unexpected went wrong."
    with self._changed:
      self._threads.discard(threading.current_thread())
      if job.stop is stop:                     # not when the user stopped it: then it is waiting already, or runs again
        job.reset(state, why)
        self._pause = self._pause or pause
        self._nothing_waits()
      self._changed.notify_all()
      self._go_on()

  def _my_turn(self, job, stop):
    """Wait until the speed limit allows one more link. A pause meanwhile counts for this one too: it did not start yet.

    Returns the entry of this link in _links.
    """
    with self._changed:
      while True:
        if stop.is_set() or self._pause:
          raise _Back(self._pause)
        now = time.monotonic()
        self._links = [link for link in self._links if now - link[0] < LINKS_SECONDS]
        if len(self._links) < LINKS:
          self._links.append(link := [now])
          job.held_until = None
          return link
        job.held_until = min(link[0] for link in self._links) + LINKS_SECONDS
        self._changed.wait(job.held_until - now)

  # ---------- one download ----------

  def _download(self, job, stop):
    """Returns a remark, or raises _Back or _Failed."""
    if not self.folder.is_dir():
      raise _Failed(f"The folder does not exist: {self.folder}", "problem")
    if self._is_there(job.id):
      return "It was already in the folder."
    if not self._site.connected:
      raise _Back(self._why_not())
    link = self._my_turn(job, stop)
    try:
      host, target = self._link(job.id)
    finally:                                   # the site counts from its answer, which can take a while
      with self._changed:
        link[0] = time.monotonic()
    part = self.folder / f"nhentai-{job.id}-{uuid.uuid4().hex}.unfinished"
    connection = self._open(host, stop)
    try:
      self._save(job, stop, connection, target, part)
      self._check(part, job.id)
      if stop.is_set():
        raise _Back("stop")
      self._rename(part, self.folder / file_name(job.id, job.title))
    finally:
      connection.close()
      _delete(part)
    return ""

  def _is_there(self, gallery_id):
    name = re.compile(rf"nhentai-{gallery_id}(?!\d).*\.zip", re.IGNORECASE | re.DOTALL)
    try:
      return any(name.fullmatch(file.name) for file in self.folder.iterdir())
    except OSError:
      raise _Failed(f"The folder cannot be read: {self.folder}", "problem") from None

  def _why_not(self):
    return "busy" if self._site.view()["state"] == "busy" else "off"

  def _link(self, gallery_id):
    """(host, path) of the zip. The site makes a new address for every download."""
    try:
      answer = self._site.post(f"/galleries/{gallery_id}/download", format="zip")
    except SiteError as error:
      if error.state in ("busy", "off", "connecting", "no_key"):
        raise _Back(self._why_not()) from None
      if error.state == "unreachable":
        raise _Failed("The site could not be reached.", "dropped") from None
      if error.state == "problem":
        status = error.more.get("status")
        raise _Failed("The site does not have it any more." if status == 404 else
                      f"The site has a problem{f' ({status})' if status else ''}.") from None
      raise _Failed({"bad_key": "The API key does not work.", "refused": "The site refused it. Maybe the API key may not download."}.get(
          error.state, "Stopped: this may not be the real site."), "problem") from None
    url = answer.get("url") if isinstance(answer, dict) else None
    if not isinstance(url, str) or not url.isascii() or not url.isprintable() or " " in url:
      raise _Failed("The site gave no download link.")
    address = urlsplit(url)
    if address.scheme != "https" or not OWN_HOST.fullmatch(address.netloc):
      raise _Failed(f"Stopped: the link goes to another server ({address.scheme}://{address.netloc[:100]}).", "problem")
    return address.netloc, (address.path or "/") + (f"?{address.query}" if address.query else "")

  def _open(self, host, stop):
    for number in range(TRIES):
      if stop.wait(PAUSE_SECONDS if number else 0):
        raise _Back("stop")
      try:
        connection = net.open_connection(host)
      except ssl.SSLCertVerificationError:
        raise _Failed("Stopped: this may not be the real server.", "problem") from None
      except (OSError, http.client.HTTPException):
        continue
      if not stop.is_set():
        return connection
      connection.close()
      raise _Back("stop")
    raise _Failed("The zip server could not be reached.", "dropped")

  def _save(self, job, stop, connection, target, part):
    try:
      connection.sock.settimeout(READ_SECONDS)
      connection.request("GET", target, headers={"User-Agent": USER_AGENT})
      connection.response_class = lambda sock, **options: http.client.HTTPResponse(_Watched(sock, stop), **options)
      answer = connection.getresponse()
    except (OSError, http.client.HTTPException):
      raise self._broke(stop) from None
    try:
      self._receive(job, stop, answer, part)
    finally:
      answer.close()                           # now, so there are never more than AT_ONCE open

  def _receive(self, job, stop, answer, part):
    if answer.status == 429:
      self._site.must_wait(net.wait_seconds(answer.getheader("Retry-After")))
      raise _Back("busy")
    if answer.status != 200:
      raise _Failed(f"The zip server answered with error {answer.status}.")
    total = job.total = answer.length or 0     # 0: the server does not say it
    if total > MAX_ZIP:
      raise _Failed("Stopped: far too big for a manga.")
    try:
      if shutil.disk_usage(self.folder).free < total + 100 * 1024 * 1024:
        raise _Failed("There is not enough space on the disk.", "problem")
      with open(part, "xb", buffering=CHUNK) as file:        # collected in memory, so the disk gets few big pieces
        done = 0
        while not total or done < total:
          try:
            data = answer.read1(CHUNK)         # what is there right now, so the page shows that it goes on
          except (OSError, http.client.HTTPException):
            raise self._broke(stop) from None
          if stop.is_set():
            raise _Back("stop")
          if not data:
            break
          done += len(data)
          if done > MAX_ZIP:
            raise _Failed("Stopped: far too big for a manga.")
          file.write(data)
          job.done = done
    except OSError as error:
      raise _Failed(f"It could not be saved: {error.strerror or 'unknown reason'}.", "problem") from None
    if done < total:                           # it ended too early
      raise self._broke(stop)

  @staticmethod
  def _broke(stop):
    return _Back("stop") if stop.is_set() else _Failed("The connection broke.", "dropped")

  @staticmethod
  def _check(part, gallery_id):
    """The same rules as before unzipping. The pictures themselves are opened then."""
    try:
      with zipfile.ZipFile(part) as file:
        check_zip(file, f"nhentai-{gallery_id}")
    except UnsafeZip as error:
      raise _Failed(f"Deleted, because {error}.") from None
    except Exception:                          # zipfile has many kinds of errors for a broken file
      raise _Failed("Deleted, because it is not a whole zip.") from None

  @staticmethod
  def _rename(part, target):
    for number in range(10):
      if target.exists():
        raise _Failed("There is already a file with this name.")
      try:
        return os.rename(part, target)
      except FileExistsError:
        continue
      except OSError:                          # a virus scanner often holds a new file for a moment
        time.sleep(0.3)
    raise _Failed("The finished zip could not get its name. Maybe another program has it open.")

  def _delete_unfinished(self):
    """What a crash left behind. Only files with our own ending; one that is still written to cannot be deleted."""
    try:
      for file in self.folder.iterdir():
        if PART.fullmatch(file.name) and file.is_file() and not file.is_symlink():
          _delete(file, tries=1)
    except OSError:
      pass


def _delete(file, tries=10):
  for number in range(tries):
    try:
      return file.unlink(missing_ok=True)
    except OSError:
      if number + 1 < tries:
        time.sleep(0.2)
