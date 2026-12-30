"""Every address of the web side: looking, the Edit page and the Admin page."""
import http.client
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from PIL import Image

from tests.support import (
    DOWNLOADS, LIBRARY, PROGRAM, TRASH, WebTest, chapters, content, make_manga, make_zip, manga, meta_of, names, picture, rename_fails_at,
    saving_fails, snapshot, start_server, trash_refuses,
)

ALPHA = LIBRARY / "Alpha"
BOOK = "Book Chapters 1-3"
META = {
    "id": 5, "title": {"english": "The Book", "japanese": "本"}, "upload_date": 1632817586, "num_favorites": 1200, "num_pages": 99,
    "scanlator": "", "tags": [{"id": 1, "type": "tag", "name": "glasses"}, "loose", {"type": "tag", "name": "Glasses"}, 7],
}


class LookingTest(WebTest):
  def setUp(self):
    super().setUp()
    self.folder = make_manga("Alpha", "Book", 3, (1, 3), meta=META)

  def test_library_and_author(self):
    (ALPHA / "face.png").write_bytes(picture("face"))
    (ALPHA / "Empty").mkdir()
    make_zip(ALPHA, "a.zip")
    (LIBRARY / "beta").mkdir()
    self.assertEqual([{"name": "Alpha", "count": 2, "thumb": True}, {"name": "beta", "count": 0, "thumb": False}], self.ok("/api/library"))
    author = self.ok("/api/author?a=Alpha")
    self.assertEqual(("Alpha", 1, True, ["Book"]), (author["name"], author["zips"], author["thumb"], [m["name"] for m in author["manga"]]))
    self.assertFalse(self.ok("/api/author?a=beta")["thumb"])
    book = author["manga"][0]
    self.assertEqual((3, {"id": 5, "title": "The Book", "japanese": "本", "uploaded": 1632817586, "favorites": 1200,
                          "tags": ["tag:glasses", "tag:loose"]}), (book["pages"], book["meta"]))
    self.assertEqual(f"{self.folder.stat().st_mtime_ns:x}", book["v"])

  def test_manga(self):
    answer = self.ok("/api/edit" + manga("Alpha", "Book"))
    self.assertEqual(("Book", 99, "The Book"), (answer["title"], answer["meta"]["pages"], answer["meta"]["title"]))
    self.assertEqual([1, None, 2], [page["chapter"] for page in answer["pages"]])
    (self.folder / "0003-chapter2.png").unlink()
    again = self.ok("/api/edit" + manga("Alpha", "Book"))
    self.assertNotEqual(answer["version"], again["version"])
    self.assertEqual(2, len(again["pages"]))

  def test_strange_meta(self):
    for raw, expected in (("[]", None), ("{", None), ('{"x": 1}', None), ('{"ids": [3, 4, true, -1, 3], "title": "T"}', {"id": 3, "ids": [3, 4], "title": "T", "english": "T", "tags": None}),
                          ('{"id": 7.0}', {"id": 7})):
      (self.folder / "meta.json").write_text(raw, encoding="utf-8")
      os.utime(self.folder / "meta.json", ns=(1, abs(hash(raw)) % 10 ** 15))
      got = self.ok("/api/edit" + manga("Alpha", "Book"))["meta"]
      self.assertEqual(None if expected is None else {k: v for k, v in expected.items() if v is not None}, got, raw)

  def test_nested_meta(self):
    """JSON with far too many lists inside each other counts as no information. The pages still open."""
    (self.folder / "meta.json").write_text('{"id": 5, "x": ' + "[" * 100_000 + "]" * 100_000 + "}", encoding="utf-8")
    self.assertIsNone(self.ok("/api/author?a=Alpha")["manga"][0]["meta"])
    self.assertEqual(3, len(self.ok("/api/edit" + manga("Alpha", "Book"))["pages"]))

  def test_pictures(self):
    book = manga("Alpha", "Book")
    self.assertEqual(picture("Book/2"), self.ok("/img" + book + "&i=1"))
    for path in ("/pthumb" + book + "&i=2", "/thumb" + book):
      self.assertTrue(self.ok(path).startswith(b"\xff\xd8"), path)
    for path in ("/img" + book + "&i=3", "/img" + book + "&i=-1", "/img" + book + "&i=x", "/pthumb" + book + "&i=9", "/thumb?a=Alpha",
                 "/thumb?a=Nobody", "/thumb" + manga("Alpha", "Nothing"), "/img" + manga("..", "Book") + "&i=0"):
      self.refused(404, path, says="Not found")
    (ALPHA / "face.png").write_bytes(picture("face"))
    self.assertTrue(self.ok("/thumb?a=Alpha").startswith(b"\xff\xd8"))

  def test_same_new_picture_asked_at_once(self):
    """The cover and page 1 are one file, and the Edit page asks for both at the same moment."""
    book = manga("Alpha", "Book")
    for number in range(5):
      Image.effect_noise((600, 900), 50 + number).save(self.folder / "0001-chapter1.png")
      with ThreadPoolExecutor(6) as pool:
        for status, answer in pool.map(self.ask, ["/thumb" + book, "/pthumb" + book + "&i=0"] * 3):
          self.assertEqual((200, b"\xff\xd8"), (status, answer[:2]))

  def test_old_previews_are_deleted(self):
    """At the start. A preview that is still shown stays, however old it is."""
    book, cache, long_ago = manga("Alpha", "Book"), PROGRAM / ".reader_cache", time.time() - 40 * 24 * 60 * 60
    self.ok("/pthumb" + book + "&i=0")
    self.ok("/pthumb" + book + "&i=1")
    for file in cache.iterdir():
      os.utime(file, (long_ago, long_ago))
    self.ok("/pthumb" + book + "&i=1")
    server, _url = start_server(LIBRARY)
    self.addCleanup(server.server_close)
    self.addCleanup(server.shutdown)
    for _ in range(100):
      if len(names(cache)) == 1:
        break
      time.sleep(0.05)
    self.assertEqual(1, len(names(cache)))
    self.assertTrue(self.ok("/pthumb" + book + "&i=0").startswith(b"\xff\xd8"))        # made again

  def test_other_formats_are_not_opened(self):
    """Pillow goes by the content. A rare format under the name of a page is not opened."""
    (self.folder / "0002.png").write_bytes(picture("rare", "TIFF"))
    self.refused(404, "/pthumb" + manga("Alpha", "Book") + "&i=1", says="Not found")
    for kind in ("JPEG", "PNG", "WEBP", "GIF", "BMP"):
      folder = make_manga("Alpha", kind, 1)
      (folder / "0001.png").write_bytes(picture("page", kind))         # a wrong name is harmless
      self.assertTrue(self.ok("/pthumb" + manga("Alpha", kind) + "&i=0").startswith(b"\xff\xd8"), kind)

  def test_pages_and_files(self):
    for path, text in (("/", "library.js"), ("/author?a=Alpha", "library.js"), ("/admin", "admin.js"), ("/edit", "edit.js"), ("/download", "download.js")):
      page = self.ok(path).decode()
      self.assertIn(text, page)
      self.assertNotIn("{{>", page)
      for part in page.split('"/static/')[1:]:
        self.assertTrue(self.ok("/static/" + part.split('"')[0]), part[:40])
    for path in ("/read", "/manga", "/nothing", "/static/js/nothing.js", "/static/../server.py", "/static/..%2f..%2fserver.py", "/api/nothing", "/api/author?a=Nobody",
                 "/api/author"):
      self.refused(404, path, says="Not found")

  def headers(self, path):
    try:
      with urllib.request.urlopen(self.url + path, timeout=30) as reply:
        return reply.headers
    except urllib.error.HTTPError as error:
      error.close()
      return error.headers

  def test_browser_does_not_guess_types(self):
    for path in ("/", "/static/js/common.js", "/api/library", "/img" + manga("Alpha", "Book") + "&i=0", "/nothing"):
      self.assertEqual("nosniff", self.headers(path)["X-Content-Type-Options"], path)
    with mock.patch("mimetypes.guess_type", return_value=("text/plain", None)):      # another program changed it in Windows
      self.assertEqual("text/javascript; charset=utf-8", self.headers("/static/js/common.js")["Content-Type"])
      self.assertEqual("text/css; charset=utf-8", self.headers("/static/css/base.css")["Content-Type"])

  def test_who_may_ask(self):
    for headers, status in (({"Host": "evil.example"}, 403), ({"Origin": "http://evil.example"}, 403), ({"Origin": self.url}, 200)):
      self.assertEqual(status, self.ask("/api/library", headers=headers)[0], headers)
      self.assertEqual(status, self.ask("/api/job/stop", b"", headers)[0], headers)
    # b"": the server refuses these before it reads the body, and Windows may then cut off a body that is still being sent
    self.assertEqual(415, self.ask("/api/job/stop", b"", {"Content-Type": "text/plain"})[0])
    self.refused(404, "/api/nothing", b"", "Not found")
    self.refused(400, "/api/job/stop", b"[1]", "Expected a JSON object.")
    self.refused(400, "/api/job/stop", b"{", "Bad request.")
    connection = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
    connection.request("POST", "/api/job/stop", headers={"Content-Type": "application/json", "Content-Length": str(2 ** 30)})
    self.assertEqual({"error": "The request is too big."}, json.loads(connection.getresponse().read()))
    connection.close()


class ChangingTest(WebTest):
  def test_delete_manga(self):
    make_manga("Alpha", "Book", 1)
    self.refused(404, "/api/manga/delete" + manga("Alpha", "Nothing"), {}, "That manga no longer exists.")
    trash_refuses.add("Book")
    self.refused(500, "/api/manga/delete" + manga("Alpha", "Book"), {}, "Could not move it to the recycle bin: the recycle bin is full")
    trash_refuses.clear()
    self.assertEqual({"deleted": "Book"}, self.ok("/api/manga/delete" + manga("Alpha", "Book"), {}))
    self.assertEqual(["Book"], names(TRASH))

  def test_merge(self):
    make_manga("Alpha", "One", 2, meta={"id": 1})
    make_manga("Alpha", "Two", 1)
    (ALPHA / "None 1").mkdir()
    (ALPHA / "None 2").mkdir()
    before = snapshot()
    for wanted, says in ((None, "at least two"), (["One"], "at least two"), (["One", "One"], "only be selected once"), (["One", ".."], "Invalid"),
                         (["One", 3], "Invalid"), (["One", "Gone"], "no longer exist"), (["None 1", "None 2"], "No image files")):
      self.refused(400, "/api/merge/plan?a=Alpha", {"names": wanted}, says)
      self.refused(400, "/api/merge/run?a=Alpha", {"names": wanted}, says)
    self.refused(404, "/api/merge/plan?a=Nobody", {"names": ["One", "Two"]}, "That author folder no longer exists.")
    self.assertEqual({"order": [{"name": "Two", "pages": 1, "chapters": 1, "subs": 0}, {"name": "One", "pages": 2, "chapters": 1, "subs": 0}],
                      "chapters": 2, "subs": 0, "output_name": "Two Chapters 1-2", "pages": 3}, self.ok("/api/merge/plan?a=Alpha", {"names": ["Two", "One"]}))
    self.assertEqual(before, snapshot())
    trash_refuses.add("One")
    self.assertEqual({"output_name": "Two Chapters 1-2", "pages": 3, "chapters": 2, "gallery_ids": 1, "recycled": ["Two"],
                      "recycle_errors": [{"name": "One", "error": "the recycle bin is full"}]}, self.ok("/api/merge/run?a=Alpha", {"names": ["Two", "One"]}))

  def test_merge_copy_fails(self):
    make_manga("Alpha", "One", 2)
    make_manga("Alpha", "Two", 1)
    with mock.patch("shutil.copy2", side_effect=OSError("disk full")):
      self.refused(400, "/api/merge/run?a=Alpha", {"names": ["One", "Two"]},
                   "Copy failed: disk full. The source folders were not touched. The half-made folder was moved to the recycle bin.")
    self.assertEqual(["One", "Two"], names(ALPHA))

  def test_one_change_at_a_time(self):
    make_manga("Alpha", "Book", 1)
    with self.server.jobs.change():
      self.refused(409, "/api/manga/delete" + manga("Alpha", "Book"), {}, "Something else is still running.")
      self.refused(409, "/api/admin/convert", {}, "Something else is still running.")


class NewChapterTest(WebTest):
  """The Edit page's "Start chapter here"."""

  def plan_and_mark(self, name, index):
    before = snapshot()
    plan = self.ok(*self.edit_request("new/plan", name, index=index))
    self.assertEqual(before, snapshot())
    self.assertEqual(plan, self.ok(*self.edit_request("new/run", name, index=index)))
    del plan["old_names"]
    return plan

  def test_first_markers(self):
    make_manga("Alpha", "A", 3)
    self.assertEqual({"lines": ["Page 1 becomes Chapter 1", "Page 3 becomes Chapter 2", 'The folder becomes "A Chapters 1-2"'],
                      "chapter": 2, "inside": False, "name": "A Chapters 1-2", "warning": ""}, self.plan_and_mark("A", 2))
    self.assertEqual(["A Chapters 1-2"], names(ALPHA))
    self.assertEqual({1: 1, 3: 2}, chapters(ALPHA / "A Chapters 1-2"))
    make_manga("Alpha", "B", 2)
    self.ok(*self.edit_request("marker/run", "B", chapter=1, start=1))
    self.assertEqual("B Chapters 1-2", self.plan_and_mark("B", 1)["name"])          # one chapter was marked already

  def test_inside(self):
    make_manga("Alpha", BOOK, 6, (1, 3, 5))
    self.assertEqual({"lines": ["Page 2 is inside Chapter 1; the new chapter goes right after it", "Page 2 becomes Chapter 2",
                                "Chapters 2-3 become Chapters 3-4", 'The folder becomes "Book Chapters 1-4"'],
                      "chapter": 2, "inside": True, "name": "Book Chapters 1-4", "warning": ""}, self.plan_and_mark(BOOK, 1))
    self.assertEqual({1: 1, 2: 2, 3: 3, 5: 4}, chapters(ALPHA / "Book Chapters 1-4"))
    self.assertEqual(["Page 6 becomes Chapter 5", 'The folder becomes "Book Chapters 1-5"'], self.plan_and_mark("Book Chapters 1-4", 5)["lines"])
    self.assertEqual(["Book Chapters 1-5"], names(ALPHA))

  def test_folder_name_keeps_the_rest(self):
    make_manga("Alpha", "nhentai-12 - [Alpha] Long Title", 3)
    self.assertEqual("nhentai-12 - [Alpha] Long Title Chapters 1-2", self.plan_and_mark("nhentai-12 - [Alpha] Long Title", 1)["name"])

  def test_folder_name_stays(self):
    make_manga("Alpha", "Ahead Chapters 1-5", 4, (1, 2))                              # chapters 3-5 have no marker
    self.assertEqual({"chapter": 3, "lines": ["Page 4 becomes Chapter 3"], "inside": False, "name": "Ahead Chapters 1-5", "warning": ""},
                     self.plan_and_mark("Ahead Chapters 1-5", 3))
    make_manga("Alpha", "A", 2)
    make_manga("Alpha", "A Chapters 1-2", 1)
    answer = self.plan_and_mark("A", 1)
    self.assertEqual(('The folder keeps its name, because "A Chapters 1-2" already exists', "A"), (answer["lines"][-1], answer["name"]))
    self.assertEqual({1: 1, 2: 2}, chapters(ALPHA / "A"))
    self.assertEqual(["0001.png"], names(ALPHA / "A Chapters 1-2"))

  def test_folder_rename_fails(self):
    make_manga("Alpha", "A", 2)
    with rename_fails_at("A Chapters 1-2"):
      answer = self.ok(*self.edit_request("new/run", "A", index=1))
    self.assertEqual(("A", "The chapter was added, but the folder could not be renamed (the file is in use)."), (answer["name"], answer["warning"]))
    self.assertEqual({1: 1, 2: 2}, chapters(ALPHA / "A"))

  def test_refused(self):
    folder = make_manga("Alpha", "A", 4, {2: "2"})
    (folder / "cover.png").write_bytes(picture("cover"))
    (folder / "0004.jpg").write_bytes(picture("twice"))
    before = snapshot()
    for index, says in ((99, "That page does not exist."), (1, "Chapter 2 already starts on this page."), (0, "A page before the first chapter"),
                        (3, "exists more than once"), (5, "is not numbered")):
      self.refused(409, *self.edit_request("new/run", "A", index=index), says)
    self.refused(400, *self.edit_request("new/plan", "A"), "Bad request.")
    with rename_fails_at("0002.png"):
      self.refused(409, *self.edit_request("new/run", "A", index=2), "Could not save the chapters (the file is in use). Nothing was changed.")
    self.assertEqual(before, snapshot())

  def test_changed_meanwhile(self):
    folder = make_manga("Alpha", "A", 4)
    old = [self.edit_request(path, "A", index=2) for path in ("new/plan", "new/run")]
    (folder / "0001.png").unlink()
    before = snapshot()
    for request in old:
      self.refused(409, *request, "Reload the page and try again.")
    self.assertEqual(before, snapshot())


class EditTest(WebTest):
  def setUp(self):
    super().setUp()
    self.book = make_manga("Alpha", BOOK, 6, (1, 3, 5), meta={"id": 1})
    make_manga("Alpha", "New", 3, meta={"id": 9})
    make_manga("Alpha", "Other Chapters 1-2", 2, (1, 2))
    self.at = manga("Alpha", BOOK)

  def send(self, path, name=BOOK, **data):
    at = manga("Alpha", name)
    return self.ok("/api/edit/" + path + at, {"version": self.ok("/api/edit" + at)["version"], **data})

  def refuse(self, status, says, path, **data):
    before = snapshot()
    self.refused(status, "/api/edit/" + path + self.at, {"version": self.ok("/api/edit" + self.at)["version"], **data}, says)
    self.assertEqual(before, snapshot())

  def test_view(self):
    view = self.ok("/api/edit" + self.at)
    self.assertEqual((BOOK, True, [{"chapter": 1, "starts": [1]}, {"chapter": 2, "starts": [3]}, {"chapter": 3, "starts": [5]}]),
                     (view["title"], view["merged"], view["chapters"]))
    self.assertEqual({"name": "0003-chapter2.png", "number": 3, "chapter": 2}, view["pages"][2])
    self.assertEqual([{"name": "New", "pages": 3, "merged": False}, {"name": "Other Chapters 1-2", "pages": 2, "merged": True}], view["others"])
    plain = self.ok("/api/edit" + manga("Alpha", "New"))
    self.assertEqual((False, [], [{"chapter": 1, "starts": []}]), (plain["merged"], plain["others"], plain["chapters"]))
    self.refused(404, "/api/edit" + manga("Alpha", "Gone"), says="That manga no longer exists.")

  def test_changed_meanwhile(self):
    for path in ("marker/plan", "marker/run", "kind/plan", "kind/run", "rearrange/plan", "rearrange/run", "replace/plan", "replace/run", "delete/plan", "delete/run"):
      self.refused(409, "/api/edit/" + path + self.at, {"version": "old"}, "Reload the page and try again.")

  def test_marker(self):
    change = {"lines": ["Chapter 2: page 3 → page 4"], "old_names": 3}
    self.assertEqual(change, self.send("marker/plan", chapter=2, start=4))
    self.assertEqual(change, self.send("marker/run", chapter=2, start=4))
    self.assertEqual({1: 1, 4: 2, 5: 3}, chapters(self.book))
    for data, status, says in (({}, 400, "Choose a chapter."), ({"chapter": 1}, 400, "Enter a page number."), ({"chapter": 9, "start": 1}, 400, "does not exist"),
                               ({"chapter": 2, "start": 4}, 409, "already starts"), ({"chapter": 2, "start": 99}, 409, "does not exist"),
                               ({"chapter": True, "start": 1}, 400, "Choose a chapter.")):
      self.refuse(status, says, "marker/run", **data)
    with saving_fails():
      self.refuse(500, "Could not save the chapters (the disk is full). Everything was rolled back.", "marker/run", chapter=2, start=3)

  def test_replace(self):
    data = {"folder": "New", "chapter": 2}
    (self.book / "cover.png").write_bytes(picture("cover"))
    self.assertEqual({"lines": ["Chapter 2: pages 3-4 (2 pages) are taken out", "Chapter 2: New (3 pages, as pages 3-5)", "Pages 5-6 become pages 6-7",
                                "1 image(s) with names that are not numbers stay as they are", "6 pages become 7 pages in total"],
                      "recycled": "New"}, self.send("replace/plan", **data))
    with rename_fails_at("0007.png"):
      self.refuse(500, "the file is in use Everything was rolled back. Nothing was changed.", "replace/run", **data)
    trash_refuses.add("New")
    self.assertEqual({"name": BOOK, "warning": "New could not be moved to the recycle bin (the recycle bin is full)."}, self.send("replace/run", **data))
    self.assertEqual("New/1", content(self.book)["0003.png"])
    self.assertEqual(([1, 9], {1: 1, 3: 2, 6: 3}), (meta_of(self.book)["ids"], chapters(self.book)))

  def test_replace_refused(self):
    (ALPHA / "Empty").mkdir()
    for status, says, data in ((400, "Choose the folder", {}), (400, "Choose the folder", {"folder": ["New"]}),
                               (409, "This folder no longer exists: Gone", {"folder": "Gone", "chapter": 1}),
                               (409, "This folder no longer exists: " + BOOK, {"folder": BOOK, "chapter": 1}),
                               (400, "No image files", {"folder": "Empty", "chapter": 1}), (409, "Enter a chapter from 1 to 3.", {"folder": "New", "chapter": "x"})):
      self.refuse(status, says, "replace/run", **data)
    self.at = manga("Alpha", "New")
    self.refuse(400, "Only a chapter of a merged manga", "replace/run", folder="Empty", chapter=1)

  def test_delete_pages(self):
    self.assertEqual({"remaining": 3, "gone": [2]}, self.send("delete/plan", numbers=[3, 4, 5]))
    for status, says, numbers in ((400, "Select at least one page.", []), (400, "Invalid page number.", ["1"]), (409, "There is no page 9", [9]),
                                  (400, "These are all the pages.", [1, 2, 3, 4, 5, 6])):
      self.refuse(status, says, "delete/run", numbers=numbers)
    with rename_fails_at("0003.png"):
      self.refuse(500, "Deleting failed: the file is in use. Everything was put back", "delete/run", numbers=[3, 4, 5])
    self.assertEqual({"deleted": 3, "remaining": 3, "warning": ""}, self.send("delete/run", numbers=[3, 4, 5]))
    self.assertEqual({"0001.png": BOOK + "/1", "0002.png": BOOK + "/2", "0003.png": BOOK + "/6"}, content(self.book))
    self.assertEqual({1: 1, 3: 3}, chapters(self.book))
    trash_refuses.add(".delete_pages_staging")
    self.assertIn("hidden folder .delete_pages_staging", self.send("delete/run", numbers=[1])["warning"])


class AdminTest(WebTest):
  A, CODE, AB = "nhentai-1 - [Alpha] a.zip", "nhentai-2.zip", "nhentai-3 - [Circle (Bee)] c.zip"

  def setUp(self):
    super().setUp()
    make_manga("Alpha", "Book", 1)
    for name in (self.A, self.CODE, self.AB):
      make_zip(DOWNLOADS, name)

  def test_downloads(self):
    (ALPHA / self.A).write_bytes(b"old")
    answer = self.ok("/api/admin/downloads")
    self.assertEqual((str(DOWNLOADS), ["Alpha"]), (answer["source"], answer["authors"]))
    self.assertEqual([(self.A, "Alpha", True, ["Alpha"]), (self.CODE, None, False, []), (self.AB, None, False, ["Circle", "Bee"])],
                     [(z["name"], z["author"], z["clash"], z["names"]) for z in answer["zips"]])

  def test_new_author(self):
    self.assertEqual({"created": "My Name", "zips": [self.AB]}, self.ok("/api/admin/author", {"zip": self.AB, "name": " My Name "}))
    for status, says, data in ((400, "Give the folder a name.", {}), (400, "cannot be empty", {"zip": self.AB, "name": " "}),
                               (400, "cannot be used", {"zip": self.AB, "name": "a/b"}), (409, "already exists: Alpha", {"zip": self.AB, "name": "alpha!"}),
                               (409, "not in the download folder any more", {"zip": "gone.zip", "name": "X"})):
      self.refused(status, "/api/admin/author", data, says)
    self.assertEqual(["Alpha", "My Name"], names(LIBRARY))

  def test_grab(self):
    for status, says, moves in ((400, "Select at least one zip.", []), (409, "not in the download folder", [{"zip": "x.zip", "author": "Alpha"}]),
                                (409, "There is no author folder", [{"zip": self.A, "author": "Nobody"}])):
      self.refused(status, "/api/admin/grab", {"moves": moves}, says)
    make_zip(DOWNLOADS, "nhentai-4.zip", extra="run.exe")
    (ALPHA / self.CODE[:-4]).mkdir()
    (ALPHA / self.AB).write_bytes(b"old")
    self.ok("/api/admin/grab", {"moves": [{"zip": name, "author": "Alpha"} for name in (self.A, self.CODE, self.AB, "nhentai-4.zip")]})
    job = self.job()
    self.assertEqual(("grab", "Moved 3, could not move 1.", 4, 4), (job["kind"], job["summary"], job["done"], job["total"]))
    self.assertEqual(["ok", "ok", "bad", "ok"], [kind for kind, _text in job["lines"]])
    self.assertEqual([self.AB], names(DOWNLOADS))
    self.assertFalse((ALPHA / self.A[:-4]).exists())           # moved, not unzipped: they wait for the Unzip button
    waiting = self.ok("/api/admin/waiting")["authors"][0]
    self.assertEqual(({self.A, self.AB, "nhentai-4.zip"}, 1), ({z["name"] for z in waiting["zips"]}, waiting["already"]))

  def test_unzip(self):
    make_zip(ALPHA, "a.zip")
    make_zip(ALPHA, "b.zip", extra="run.exe")
    make_zip(ALPHA, "c.zip")
    (ALPHA / "c").mkdir()
    waiting = self.ok("/api/admin/waiting")["authors"]
    self.assertEqual([("Alpha", ["a.zip", "b.zip"], 1)], [(a["author"], [z["name"] for z in a["zips"]], a["already"]) for a in waiting])
    self.refused(400, "/api/admin/unzip", {}, "Select at least one zip.")
    self.refused(409, "/api/admin/unzip", {"zips": [{"author": "Alpha", "zip": "c.zip"}]}, "This zip is not waiting any more: c.zip")
    self.ok("/api/admin/unzip", {"zips": [{"author": "Alpha", "zip": name} for name in ("a.zip", "b.zip")]})
    self.assertEqual("Unzipped 1 of 2. The others were kept as they are.", self.job()["summary"])
    self.assertEqual(["001.png", "002.png"], names(ALPHA / "a"))

  def test_convert(self):
    (ALPHA / "Book" / "x.png").write_bytes(b"broken")
    make_manga("Alpha", "Good", 2)
    (ALPHA / "face.png").write_bytes(picture("face"))
    self.ok("/api/admin/convert", {})
    job = self.job()
    self.assertEqual("4 images converted, 1 renamed, 0 skipped, 1 failed. 1 folders changed, 0 had nothing to do.", job["summary"])
    self.assertEqual(["ok", "warn", "bad", "ok"], [kind for kind, _text in job["lines"]])
    self.assertEqual(["0001.webp", "0002.webp"], names(ALPHA / "Good"))

  def test_stop_converting(self):
    book = make_manga("Alpha", "Long", 400)
    self.ok("/api/admin/convert", {})
    self.ok("/api/job/stop", {})
    self.assertIn("Stopped.", self.job()["summary"])
    self.assertEqual([f"{page:04d}" for page in range(1, 401)], [name.split(".")[0] for name in names(book)])
    self.ok("/api/admin/convert", {})
    self.job()
    self.assertEqual([f"{page:04d}.webp" for page in range(1, 401)], names(book))

  def test_stop_inside_a_manga(self):
    """The pictures of the manga that was not finished are counted too."""
    shutil.rmtree(ALPHA / "Book")                              # only the long one, so every number is about it
    book = make_manga("Alpha", "Long", 400)
    (book / "0001.png").write_bytes(b"broken")
    self.ok("/api/admin/convert", {})
    for _ in range(1000):                                      # until a few pictures are done
      if any(name.endswith(".webp") for name in names(book)):
        break
      time.sleep(0.01)
    self.ok("/api/job/stop", {})
    job = self.job()
    done = len([name for name in names(book) if name.endswith(".webp")])
    self.assertTrue(0 < done < 399, done)
    self.assertEqual(f"Stopped. The folders finished so far are remembered. {done} images converted, 0 renamed, 0 skipped, 1 failed. "
                     "1 folders changed, 0 had nothing to do.", job["summary"])
    self.assertEqual(["warn", f"Alpha/Long: stopped, {done} converted so far"], job["lines"][0])
    self.assertIn("[FAILED] 0001.png", job["lines"][1][1])

  def test_names(self):
    make_manga("Alpha", "Added", 4, (1, 2, 4))
    make_manga("Alpha", "Behind Chapters 1-2", 3, (1, 2, 3))
    make_manga("Alpha", "Ahead Chapters 1-5", 3, (1, 3))
    make_manga("Alpha", "Right Chapters 1-2", 2, (1, 2))
    make_manga("Alpha", "Single", 2, (1,))
    make_manga("Alpha", "None", 2)
    make_manga("Beta", "Unmarked Chapters 1-2", 2)
    make_manga("Beta", "One Chapters 1-2", 2, (1,))
    make_manga("Beta", "Taken", 2, (1, 2))
    make_manga("Beta", "Taken Chapters 1-2", 2, (1, 2))
    gap, twice, order = (make_manga("Beta", name, 3, (1, 2)) for name in ("Gap", "Twice", "Wrong order"))
    (gap / "0003.png").rename(gap / "0003-chapter4.png")
    (twice / "0003.png").rename(twice / "0003-chapter2.png")
    (order / "0001-chapter1.png").rename(order / "0001-chapter3.png")
    (order / "0003.png").rename(order / "0003-chapter1.png")

    before = snapshot()
    found = {f["name"]: f for f in self.ok("/api/admin/names")["found"]}
    self.assertEqual(before, snapshot())
    self.assertEqual({
        "Added": ("Added Chapters 1-3", "3 chapters are marked, the name does not say so.", True),
        "Behind Chapters 1-2": ("Behind Chapters 1-3", "3 chapters are marked, the name says 2.", True),
        "Ahead Chapters 1-5": ("Ahead Chapters 1-2", "2 chapters are marked, the name says 5.", False),
        "Unmarked Chapters 1-2": (None, "The name says Chapters 1-2, but no chapter is marked.", False),
        "One Chapters 1-2": (None, "The name says Chapters 1-2, but only chapter 1 is marked.", False),
        "Taken": (None, 'It should be called "Taken Chapters 1-2", but that folder already exists.', False),
        "Gap": (None, "Chapter 3 has no marker.", False),
        "Twice": (None, "Chapter 2 is marked more than once.", False),
        "Wrong order": (None, "Chapter 2 starts before chapter 1.", False),
    }, {name: (f["new_name"], f["why"], f["sure"]) for name, f in found.items()})

    pages = content(ALPHA / "Added")
    chosen = [{key: found[name][key] for key in ("author", "name", "new_name")} for name in ("Added", "Behind Chapters 1-2", "Ahead Chapters 1-5")]
    chosen += [{"author": "Alpha", "name": "Right Chapters 1-2", "new_name": "Other"}, {"author": "Beta", "name": "Gap", "new_name": None},
               {"author": "Alpha", "name": "../Beta", "new_name": "x"}]
    with rename_fails_at("Behind Chapters 1-3"):
      result = self.ok("/api/admin/names/fix", {"chosen": chosen})
    changed = "it was changed since the check"
    self.assertEqual({"renamed": 2, "failed": ["Behind Chapters 1-2: the file is in use", f"Right Chapters 1-2: {changed}", f"Gap: {changed}",
                                               f"../Beta: {changed}"]}, result)
    self.assertEqual(pages, content(ALPHA / "Added Chapters 1-3"))
    self.assertTrue({"Ahead Chapters 1-2", "Behind Chapters 1-2", "Right Chapters 1-2"} <= set(names(ALPHA)))
    for wrong in ({}, {"chosen": []}, {"chosen": ["Added"]}):
      self.refused(400, "/api/admin/names/fix", wrong, "Select at least one folder.")

  def test_no_downloads_folder(self):
    DOWNLOADS.rename(DOWNLOADS.with_name("away"))
    self.refused(404, "/api/admin/downloads", says="The download folder cannot be read")
    DOWNLOADS.with_name("away").rename(DOWNLOADS)


class DuplicatesTest(WebTest):
  """Admin > Find duplicates. Only looks; deleting is the same as in the library."""

  def found(self):
    before = snapshot()
    answer = self.ok("/api/admin/duplicates")["found"]
    self.assertEqual(before, snapshot())
    return [(one["rule"], one["what"], sorted(item["name"] for item in one["manga"])) for one in answer]

  def test_same_number(self):
    make_manga("Alpha", "All Chapters 1-3", 1, meta={"id": 1, "ids": [1, 2, 3]})
    make_manga("Alpha", "Two", 1, meta={"id": 2})
    make_manga("Beta", "nhentai-3 - Three", 1)
    make_manga("Beta", "nhentai-4 - Four", 1)
    make_manga("Beta", "Zero", 1, meta={"id": 0})
    make_manga("Gamma", "Zero again", 1, meta={"id": 0})
    self.assertEqual([("number", [2, 3], ["All Chapters 1-3", "Two", "nhentai-3 - Three"])], self.found())        # one group, not two
    self.ok("/api/manga/delete" + manga("Alpha", "All Chapters 1-3"), {})
    self.assertEqual([], self.found())

  def test_same_title(self):
    def book(author, name, title=None, language=None, **more):
      tags = [{"id": 1, "type": "language", "name": "translated"}] + ([{"id": 2, "type": "language", "name": language}] if language else [])
      return make_manga(author, name, 1, meta={"title": {"english": title}, "tags": tags, **more} if title else None)
    book("Alpha", "a", "(C99) [Alpha] Tea at Noon (Parody) [English]", "english")
    book("Alpha", "b", "[Alpha] Tea at noon! {Someone}", "english")
    book("Alpha", "c", "[Alpha] Tea at Noon", "japanese")                                # another language is another manga
    book("Beta", "d", "[Beta] Tea at Noon", "english")                                   # and so is another author
    self.assertEqual([("title", "Tea at Noon", ["a", "b"])], self.found())
    book("Alpha", "nhentai-7 - [Alpha] Tea at Noon")                                     # does not say its language
    self.assertEqual([["a", "b", "nhentai-7 - [Alpha] Tea at Noon"], ["c", "nhentai-7 - [Alpha] Tea at Noon"]], [names for _, _, names in self.found()])
    for name in ("Boats (Part 1)", "Boats (Part 2)", "本 1", "本 2", "夜 1", "[x]", "[y]"):
      book("Gamma", name)
    self.assertEqual(2, len(self.found()))
    book("Gamma", "[Gamma] 12 Boats (Part 2) Chapters 1-4")
    self.assertEqual(("title", "Boats (Part 2)", ["Boats (Part 2)", "[Gamma] 12 Boats (Part 2) Chapters 1-4"]), self.found()[-1])

  def test_both_and_strange(self):
    """The same number and the same title are shown once. Empty folders and broken files are no problem."""
    make_manga("Alpha", "A", 1, meta={"id": 5, "title": "Book"})
    folder = make_manga("Alpha", "B", 2, meta={"id": 5, "title": "Book", "num_favorites": 7, "tags": ["x", {"type": "language", "name": "english"}, {"type": "language", "name": 5}]})
    (LIBRARY / "Alpha" / "nhentai-5 - Empty").mkdir()
    (make_manga("Alpha", "Broken", 1) / "meta.json").write_text("{", encoding="utf-8")
    self.assertEqual([("number", [5], ["A", "B"])], self.found())
    self.assertEqual({"author": "Alpha", "name": "B", "pages": 2, "v": f"{folder.stat().st_mtime_ns:x}", "favorites": 7, "galleries": 1, "languages": ["english"]},
                     self.ok("/api/admin/duplicates")["found"][0]["manga"][1])
