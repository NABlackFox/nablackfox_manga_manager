"""The one place that talks to the site. Nothing here connects before connect() is called.

The API key is a password, so:
- it is only sent to HOST, encrypted, after the site proved with its certificate that it is HOST;
- http.client never follows a redirect, so the key cannot be passed on to another website;
- it is in no message, and neither is the text of an error (a wrong header would repeat the key).
"""
import http.client
import ssl
import threading
import time

HOST = "nhentai.net"
API = "/api/v2"
USER_AGENT = "MangaManager/1.0"

# The site often drops a new connection, but is fast when one works: short waits and quick retries.
TRIES = 6
TRY_SECONDS = 5             # for opening one connection
PAUSE_SECONDS = 1           # between two tries
TOTAL_SECONDS = 35          # for everything together
MAX_WAIT = 3600             # believe at most this "wait so many seconds" from the site
MAX_ANSWER = 1024 * 1024

# the states: off, connecting, connected, unreachable, unsafe, bad_key, refused, busy, problem, no_key


def open_connection():
  """A new encrypted connection to the site. Raises OSError, also when the certificate is wrong."""
  safe = ssl.create_default_context()           # checks the certificate and the name in it
  safe.minimum_version = ssl.TLSVersion.TLSv1_2
  connection = http.client.HTTPSConnection(HOST, timeout=TRY_SECONDS, context=safe)
  try:
    connection.connect()
  except BaseException:
    connection.close()
    raise
  return connection


def _usable(key):
  return key.isascii() and key.isprintable() and " " not in key


def _wait_seconds(text):
  """The site's Retry-After, or a minute when it does not say."""
  return min(int(text), MAX_WAIT) if text and text.isascii() and text.isdigit() and len(text) < 10 else 60


class Site:
  def __init__(self, key):
    self._key = key
    self._lock = threading.Lock()
    self._connection = None
    self._run = 0                  # goes up with every connect and disconnect, so an old try knows it is not wanted
    self._cancelled = threading.Event()
    self._busy_until = 0.0
    self._set("off")

  # ---------- what the page uses ----------

  def view(self):
    with self._lock:
      if not self._key:
        return {"state": "no_key"}
      if self._state["state"] == "busy":
        left = self._busy_until - time.monotonic()
        if left <= 0:
          self._set("off")
        else:
          return {"state": "busy", "wait": int(left) + 1}
      return dict(self._state)

  def connect(self):
    """Start connecting in the background. Does nothing when that is already going on, or the site said to wait."""
    if self.view()["state"] in ("no_key", "busy"):
      return
    with self._lock:
      if self._state["state"] in ("connecting", "connected"):
        return
      if not _usable(self._key):
        return self._set("bad_key")
      self._run += 1
      self._cancelled = cancelled = threading.Event()
      self._set("connecting", number=1, of=TRIES)
      threading.Thread(target=self._work, args=(self._run, cancelled), daemon=True).start()

  def disconnect(self):
    """Also cancels connecting. A wait that the site asked for stays."""
    with self._lock:
      self._run += 1
      self._cancelled.set()
      connection, self._connection = self._connection, None
      if self._state["state"] != "busy":
        self._set("off")
    if connection:
      connection.close()

  # ---------- the work ----------

  def _set(self, state, **more):
    self._state = {"state": state, **more}

  def _work(self, run, cancelled):
    connection = None
    try:
      connection, state, more = self._try_to_connect(run, cancelled)
    except Exception:              # the text of the error is not shown on purpose, see the top of this file
      state, more = "problem", {}
    with self._lock:
      wanted = run == self._run
      if wanted:
        if state == "busy":
          self._busy_until = time.monotonic() + more["wait"]
        self._set(state, **more)
        if state == "connected":
          self._connection, connection = connection, None
    if connection:
      connection.close()

  def _try_to_connect(self, run, cancelled):
    """(connection, state, details). Only a connection that broke is tried again, never an answer of the site."""
    end = time.monotonic() + TOTAL_SECONDS
    for number in range(1, TRIES + 1):
      if number > 1 and cancelled.wait(PAUSE_SECONDS) or cancelled.is_set() or time.monotonic() >= end:
        break
      with self._lock:
        if run == self._run:
          self._set("connecting", number=number, of=TRIES)
      started = time.monotonic()
      connection = None
      try:
        connection = open_connection()
        if cancelled.is_set():
          return connection, "off", {}
        connection.sock.settimeout(max(1, end - time.monotonic()))
        state, more = self._check_key(connection)
      except ssl.SSLCertVerificationError:
        return connection, "unsafe", {}
      except (OSError, http.client.HTTPException):
        if connection:
          connection.close()
        continue
      if state == "connected":
        more = {"seconds": round(time.monotonic() - started, 1)}
      return connection, state, more
    return None, "unreachable", {}

  def _check_key(self, connection):
    """Ask for the own profile: the smallest question that needs a working key. Only the status is used."""
    connection.request("GET", API + "/user", headers={
        "Authorization": "Key " + self._key, "User-Agent": USER_AGENT, "Accept": "application/json",
    })
    answer = connection.getresponse()
    answer.read(MAX_ANSWER)
    if answer.status == 200:
      return "connected", {}
    if answer.status == 401:
      return "bad_key", {}
    if answer.status == 403:
      return "refused", {}
    if answer.status == 429:
      return "busy", {"wait": _wait_seconds(answer.getheader("Retry-After"))}
    return "problem", {"status": answer.status}
