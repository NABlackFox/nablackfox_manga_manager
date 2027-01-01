"""The one place that talks to the site. Nothing here connects before connect() is called.

The API key is a password, so:
- it is only sent to HOST, encrypted, after the site proved with its certificate that it is HOST;
- http.client never follows a redirect, so the key cannot be passed on to another website;
- it is in no message, and neither is the text of an error (a wrong header would repeat the key).

A connection is only used and closed by the one who has it in hand: it is taken out of its place before it is used.
"""
import http.client
import json
import re
import ssl
import threading
import time
from collections import namedtuple
from urllib.parse import urlencode

HOST = "nhentai.net"
OWN_HOST = re.compile(r"(?:[a-z0-9-]+\.)?nhentai\.net")      # the site and its picture servers, nothing else
API = "/api/v2"
USER_AGENT = "MangaManager/1.0"

# The site often drops a new connection, but is fast when one works: short waits and quick retries.
TRIES = 6
TRY_SECONDS = 5             # for opening one connection
READ_SECONDS = 15           # for an answer that does not come
PAUSE_SECONDS = 1           # between two tries
TOTAL_SECONDS = 35          # for everything together
MAX_WAIT = 3600             # believe at most this "wait so many seconds" from the site
MAX_ANSWER = 4 * 1024 * 1024

Answer = namedtuple("Answer", "status body wait")


class SiteError(Exception):
  """Why the site did not give what was asked. state is one of:
  off, connecting, unreachable, unsafe, bad_key, refused, busy, problem, no_key   (and "connected" is the good one)"""

  def __init__(self, state, **more):
    super().__init__(state)
    self.state, self.more = state, more


# ---------- one question over one connection ----------

def open_connection(host):
  """A new encrypted connection to the site. Raises OSError, also when the certificate is wrong."""
  if not OWN_HOST.fullmatch(host):
    raise ValueError("not a server of the site")
  safe = ssl.create_default_context()           # checks the certificate and the name in it
  safe.minimum_version = ssl.TLSVersion.TLSv1_2
  connection = http.client.HTTPSConnection(host, timeout=TRY_SECONDS, context=safe)
  connection.auto_open = 0                      # never opens itself again behind our back
  try:
    connection.connect()
  except BaseException:
    connection.close()
    raise
  return connection


def exchange(connection, host, target, headers, limit, wanted, seconds=READ_SECONDS, method="GET", body=None):
  """Ask one question. Opens a connection when there is none. Returns (connection to use again or None, Answer).

  wanted() is asked again after opening, so nothing is sent any more once the user pressed Disconnect.
  After an error the connection is closed. body: bytes of JSON that are sent along.
  """
  try:
    if connection is None:
      connection = open_connection(host)
    if not wanted():
      raise SiteError("off")
    connection.sock.settimeout(seconds)
    if body is not None:
      headers = {"Content-Type": "application/json", **headers}
    connection.request(method, target, body, {"User-Agent": USER_AGENT, **headers})
    answer = connection.getresponse()
    if answer.length is not None and answer.length > limit:
      raise SiteError("problem")
    content = answer.read(limit + 1)
    if len(content) > limit:
      raise SiteError("problem")
    if answer.length:                           # the connection broke in the middle
      raise http.client.IncompleteRead(b"")
  except BaseException:
    if connection:
      connection.close()
    raise
  if answer.will_close:
    connection.close()
    connection = None
  return connection, Answer(answer.status, content, wait_seconds(answer.getheader("Retry-After")))


def wait_seconds(text):
  """The site's Retry-After, or a minute when it does not say."""
  return min(int(text), MAX_WAIT) if text and text.isascii() and text.isdigit() and len(text) < 10 else 60


def _usable(key):
  return key.isascii() and key.isprintable() and " " not in key


def _judge(answer):
  if answer.status == 401:
    raise SiteError("bad_key")
  if answer.status == 403:
    raise SiteError("refused")
  if answer.status == 429:
    raise SiteError("busy", wait=answer.wait)
  if answer.status != 200:
    raise SiteError("problem", status=answer.status)


# ---------- the switch, and questions to the API ----------

class Site:
  def __init__(self, key):
    self._key = key
    self._lock = threading.Lock()              # for the fields below, only held for a moment
    self._talking = threading.Lock()           # one question to the API at a time
    self._connection = None                    # the one that is not in use right now
    self._cancelled = threading.Event()        # a new one for every connect, so an old try knows it is not wanted
    self._busy_until = 0.0
    self._set("off")

  def view(self):
    """What the page shows: {"state": ...} and details."""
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

  @property
  def connected(self):
    return self.view()["state"] == "connected"

  def connect(self):
    """Start connecting in the background. Does nothing when that is already going on, or the site said to wait."""
    if self.view()["state"] in ("no_key", "busy"):
      return
    with self._lock:
      if self._state["state"] in ("connecting", "connected"):
        return
      if not _usable(self._key):
        return self._set("bad_key")
      self._cancelled = cancelled = threading.Event()
      self._set("connecting", number=1, of=TRIES)
      threading.Thread(target=self._first_question, args=(cancelled,), daemon=True).start()

  def disconnect(self):
    """Also cancels connecting. A wait that the site asked for stays."""
    self._stop("off")

  def must_wait(self, seconds):
    """The site, or one of its picture servers, said that there were too many requests: everything stops."""
    self._stop("busy", wait=seconds)

  def get(self, path, **params):
    """Ask the API and return the decoded JSON. Raises SiteError. Opens the connection again when it was dropped."""
    return self._question("GET", path, params)

  def post(self, path, body=None, **params):
    """Like get. Only for a question that does no harm when it arrives twice. body: what is sent as JSON, params are in the address."""
    return self._question("POST", path, params, None if body is None else json.dumps(body).encode())

  # ---------- inside ----------

  def _question(self, method, path, params, body=None):
    with self._talking:
      with self._lock:
        if not self._key or self._state["state"] != "connected":
          raise SiteError(self._state["state"] if self._key else "no_key")
        cancelled = self._cancelled
        connection, self._connection = self._connection, None
      try:
        connection, answer = self._ask(connection, path + ("?" + urlencode(params) if params else ""), cancelled, method=method, body=body)
        self._put_back(connection, cancelled)
        _judge(answer)
        return json.loads(answer.body)
      except SiteError as error:
        if error.state in ("unreachable", "unsafe", "bad_key", "busy"):      # no use to go on
          self._stop(error.state, cancelled, **error.more)
        raise
      except Exception:                        # the text of the error is not shown on purpose, see the top of this file
        raise SiteError("off" if cancelled.is_set() else "problem") from None

  def _set(self, state, **more):
    if state == "busy":
      self._busy_until = time.monotonic() + more["wait"]
    self._state = {"state": state, **more}

  def _stop(self, state, only=None, **more):
    """End the connection. only: not when the user disconnected or connected again meanwhile."""
    with self._lock:
      if only is not None and (only is not self._cancelled or only.is_set()):
        return
      self._cancelled.set()
      connection, self._connection = self._connection, None
      if state != "off" or self._state["state"] != "busy":
        self._set(state, **more)
    if connection:
      connection.close()

  def _put_back(self, connection, cancelled):
    with self._lock:
      if not cancelled.is_set():
        self._connection, connection = connection, None
    if connection:
      connection.close()

  def _first_question(self, cancelled):
    """Ask for the own profile: the smallest question that needs a working key. Only the status is used."""
    started = time.monotonic()

    def show(number):
      nonlocal started
      started = time.monotonic()
      with self._lock:
        if not cancelled.is_set():
          self._set("connecting", number=number, of=TRIES)
    try:
      connection, answer = self._ask(None, "/user", cancelled, show)
      self._put_back(connection, cancelled)
      _judge(answer)
    except SiteError as error:
      return self._stop(error.state, cancelled, **error.more)
    except Exception:
      return self._stop("problem", cancelled)
    with self._lock:
      if not cancelled.is_set():
        self._set("connected", seconds=round(time.monotonic() - started, 1))

  def _ask(self, connection, path, cancelled, show=lambda number: None, method="GET", body=None):
    """(connection, Answer). Only a connection that broke is tried again, never an answer of the site."""
    end = time.monotonic() + TOTAL_SECONDS
    headers = {"Authorization": "Key " + self._key, "Accept": "application/json"}
    number = 0
    while not cancelled.is_set() and time.monotonic() < end:
      if connection is None:                   # an old connection that was dropped meanwhile does not count as a try
        number += 1
        if number > TRIES or number > 1 and cancelled.wait(PAUSE_SECONDS):
          break
        show(number)
      try:
        return exchange(connection, HOST, API + path, headers, MAX_ANSWER, lambda: not cancelled.is_set(),
                        max(1, min(READ_SECONDS, end - time.monotonic())), method, body)
      except ssl.SSLCertVerificationError:
        raise SiteError("unsafe") from None
      except (OSError, http.client.HTTPException):
        connection = None
    raise SiteError("off" if cancelled.is_set() else "unreachable")
