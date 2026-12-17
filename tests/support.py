"""What every test needs: a throwaway library, a pretend recycle bin, typed keys and web requests.

Import this before anything else of the program. It points the program at a temporary folder, so a test can
never touch the real manga, the real downloads or the real recycle bin.

The tests only use the program from the outside (typed keys and web addresses). They do not know how it is built
inside, so they stay the same when the code is reorganised.
"""
import asyncio
import atexit
import contextlib
import hashlib
import io
import json
import os
import shutil
import socket
import sys
import tempfile
import time
import types
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock
from urllib.parse import quote

# ---------- the temporary folders (this part has to run before the program is imported) ----------

WORK = Path(tempfile.mkdtemp(prefix="manga_manager_tests_")).resolve()
LIBRARY, DOWNLOADS, TRASH, PROGRAM = (WORK / name for name in ("library", "downloads", "trash", "program"))
for _folder in (LIBRARY, DOWNLOADS, TRASH, PROGRAM):
  _folder.mkdir()
atexit.register(shutil.rmtree, WORK, ignore_errors=True)

os.environ["MANGA_ROOT"], os.environ["ZIP_SOURCE_FOLDER"] = str(LIBRARY), str(DOWNLOADS)
os.environ["DOWNLOAD_FOLDER"] = str(DOWNLOADS)
os.environ["NHENTAI_API_KEY"] = ""             # a test never gets the real key
os.environ["COLUMNS"] = "100"                  # the same screen width everywhere

import config  # noqa: E402

if config.NHENTAI_API_KEY:
  raise SystemExit("Stopped: the tests would use the real API key. Run them with:  py -m unittest")

if config.MANGA_ROOT != LIBRARY or config.ZIP_FOLDERS != [DOWNLOADS] or config.DOWNLOAD_FOLDER != DOWNLOADS:
  raise SystemExit("Stopped: the tests would touch the real folders. Run them with:  py -m unittest")
config.PROJECT_ROOT = PROGRAM                  # webp_converted.json and the thumbnail cache

trash_refuses = set()                          # names the pretend recycle bin does not take


def _pretend_trash(path):
  path = Path(path)
  if path.name in trash_refuses:
    raise OSError("the recycle bin is full")
  target, number = TRASH / path.name, 1
  while target.exists():
    number += 1
    target = TRASH / f"{path.name} ({number})"
  shutil.move(str(path), str(target))


sys.modules["send2trash"] = types.SimpleNamespace(send2trash=_pretend_trash)

# ---------- no internet ----------

outside = []                                   # where the program tried to connect to, outside this computer
_real_create_connection = socket.create_connection


def _only_this_computer(address, *args, **options):
  if address[0] not in ("127.0.0.1", "localhost"):
    outside.append(address)
    raise OSError("the tests do not use the internet")
  return _real_create_connection(address, *args, **options)


socket.create_connection = _only_this_computer

# ---------- typed keys ----------

import prompt_toolkit  # noqa: E402
from prompt_toolkit.application import create_app_session, get_app  # noqa: E402
from prompt_toolkit.input import create_pipe_input  # noqa: E402
from prompt_toolkit.output import DummyOutput  # noqa: E402

ESC, ENTER, CTRL_R = "\x1b", "\r", "\x12"
_real_prompt = prompt_toolkit.prompt
_keys = []                                     # what is typed next, one entry per question


def _next_keys(question):
  question = getattr(question, "value", question)        # the text of an ANSI(...)
  print(question, end="")
  if not _keys:
    raise AssertionError(f"The program asked one question more than expected: {question!r}")
  keys = _keys.pop(0)
  print(f"<{keys!r}>")
  return keys


def _typed_prompt(question="", **options):
  """The real prompt_toolkit question with its real key bindings, only the keys come from the test."""
  keys = _next_keys(question)
  with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
    pipe.send_text(keys)
    return _real_prompt(question, pre_run=lambda: _start_question(keys), **options)


def _start_question(keys):
  app = get_app()
  app.ttimeoutlen = 0.01                       # after Esc, normally half a second to see if more keys follow

  def give_up():
    if app.is_running and not app.is_done:
      app.exit(exception=AssertionError(f"The question does not react to {keys!r}"))
  asyncio.get_running_loop().call_later(5, give_up)      # without this, a wrong key would wait forever


prompt_toolkit.prompt = _typed_prompt

import main  # noqa: E402
from web.server import start_server  # noqa: E402

# ---------- fake manga ----------

_labels = {}                                   # md5 of a picture -> "Book/3", to recognise a page after renaming


def picture(label, kind="PNG"):
  """A small real picture that is different for every label."""
  from PIL import Image
  digest = hashlib.md5(label.encode()).digest()
  image = Image.new("RGB", (6, 9), tuple(digest[:3]))
  for i in range(12):
    image.putpixel((i % 6, i // 6), tuple(digest[i:i + 3]))
  data = io.BytesIO()
  image.save(data, kind)
  _labels[hashlib.md5(data.getvalue()).hexdigest()] = label
  return data.getvalue()


def make_manga(author, name, pages, chapters=(), meta=None, ext=".png", width=4, saved=False):
  """A manga folder. `chapters` lists the pages that start chapter 1, 2, 3 ..., or is {page: marker} like {5: "2-5"}.

  An old manga has them in the file names. saved=True makes a new one, with the chapters in its meta.json.
  """
  folder = LIBRARY / author / name
  folder.mkdir(parents=True)
  starts = chapters if isinstance(chapters, dict) else {page: number for number, page in enumerate(chapters, start=1)}
  for page in range(1, pages + 1):
    marker = f"-chapter{starts[page]}" if page in starts and not saved else ""
    (folder / f"{page:0{width}d}{marker}{ext}").write_bytes(picture(f"{name}/{page}"))
  if saved:
    numbers = [{"chapter": json.loads(str(chapter).replace("-", ".")), "page": page} for page, chapter in starts.items()]
    meta = {**(meta or {}), "manga_manager": {"chapters": numbers}}
  if meta:
    (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
  return folder


def make_zip(folder, name, pages=2, meta=None, extra=None):
  folder.mkdir(parents=True, exist_ok=True)
  with zipfile.ZipFile(folder / name, "w") as file:
    # ZipInfo gives every entry the same date, so the same zip is always the same file
    for page in range(1, pages + 1):
      file.writestr(zipfile.ZipInfo(f"{page:03d}.png"), picture(f"{name}/{page}"))
    if meta:
      file.writestr(zipfile.ZipInfo("meta.json"), json.dumps(meta))
    if extra:
      file.writestr(zipfile.ZipInfo(extra), b"MZ")
  return folder / name


def names(folder):
  return sorted(item.name for item in Path(folder).iterdir())


def content(folder):
  """{file name: the page it was when it was made}, so a page in the wrong place is noticed."""
  return {
      item.name: _labels.get(hashlib.md5(item.read_bytes()).hexdigest(), "?")
      for item in sorted(Path(folder).iterdir()) if item.is_file() and item.suffix != ".json"
  }


def meta_of(folder):
  return json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))


def chapters(folder):
  """{page: chapter} as it is saved in the meta.json. Also checks that no file name has an old marker any more."""
  old = [name for name in names(folder) if "-chapter" in name]
  assert not old, f"Old markers are left: {old}"
  return {entry["page"]: entry["chapter"] for entry in meta_of(folder)["manga_manager"]["chapters"]}


def snapshot():
  """Every file of the library, the downloads and the recycle bin with its content."""
  return {
      item.relative_to(WORK).as_posix(): hashlib.md5(item.read_bytes()).hexdigest() if item.is_file() else "folder"
      for root in (LIBRARY, DOWNLOADS, TRASH) for item in sorted(root.rglob("*"))
  }


@contextlib.contextmanager
def rename_fails_at(name):
  """Every attempt to rename a file TO this name fails once, like a file that is in use."""
  real, failed = Path.rename, []

  def rename(self, target):
    if Path(target).name == name and not failed:
      failed.append(name)
      raise OSError("the file is in use")
    return real(self, target)

  with mock.patch.object(Path, "rename", rename):
    yield
  if not failed:
    raise AssertionError(f"Nothing was renamed to {name}")


def saving_fails():
  """No meta.json can be saved, like on a full disk."""
  return mock.patch("os.replace", side_effect=OSError("the disk is full"))


# ---------- test cases ----------

class LibraryTest(unittest.TestCase):
  """A test that starts with empty folders."""

  def setUp(self):
    for root in (LIBRARY, DOWNLOADS, TRASH, PROGRAM):
      shutil.rmtree(root, ignore_errors=True)
      root.mkdir(exist_ok=True)
    trash_refuses.clear()


def _run_manager():
  """Start like "py main.py manage"."""
  with mock.patch("sys.argv", ["main.py", "manage"]):
    main.main()


class TerminalTest(LibraryTest):
  def type(self, *keys, start=None):
    """Type into the program, one entry per question. Returns everything that was shown."""
    _keys[:] = keys
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
      (start or _run_manager)()
    self.assertEqual([], _keys, "The program stopped asking too early:\n" + shown.getvalue()[-2000:])
    self.shown = shown.getvalue()
    return self.shown

  def author(self, name, *keys):
    """Open an author, type the keys in their menu, and go back out again."""
    return self.type(name + ENTER, *keys, ESC, ESC)

  def admin(self, *keys):
    return self.type("admin" + ENTER, *keys, ESC, ESC)

  def assertShown(self, *texts):
    for text in texts:
      self.assertIn(text, self.shown)


class WebTest(LibraryTest):
  def setUp(self):
    super().setUp()
    self.server, url = start_server(LIBRARY)
    self.url = url.rstrip("/")
    self.addCleanup(self._close)

  def _close(self):
    self.server.shutdown()
    self.server.server_close()

  def ask(self, path, data=None, headers=None):
    """GET, or POST when there is data. Returns (status, answer)."""
    if data is not None and not isinstance(data, bytes):
      data = json.dumps(data).encode()
    request = urllib.request.Request(self.url + path, data, {"Content-Type": "application/json", **(headers or {})})
    try:
      with urllib.request.urlopen(request, timeout=30) as reply:
        status, kind, body = reply.status, reply.headers["Content-Type"], reply.read()
    except urllib.error.HTTPError as error:
      status, kind, body = error.code, error.headers["Content-Type"], error.read()
      error.close()
    return status, json.loads(body) if kind == "application/json" else body

  def ok(self, path, data=None):
    status, answer = self.ask(path, data)
    self.assertEqual(200, status, (path, answer))
    return answer

  def refused(self, status, path, data=None, says=""):
    got, answer = self.ask(path, data)
    self.assertEqual(status, got, (path, data, answer))
    self.assertIn(says, answer["error"] if isinstance(answer, dict) else answer.decode())

  def edit_request(self, path, name, **data):
    """What the Edit page sends for a manga of Alpha: (address, data with the version of the folder)."""
    at = manga("Alpha", name)
    return "/api/edit/" + path + at, {"version": self.ok("/api/edit" + at)["version"], **data}

  def job(self):
    """Wait for the running job and return it."""
    for _ in range(300):
      job = self.ok("/api/job")["job"]
      if not job["running"]:
        return job
      time.sleep(0.05)
    self.fail("The job did not finish")


def manga(author, name):
  """The ?a=...&m=... part of an address."""
  return f"?a={quote(author)}&m={quote(name)}"
