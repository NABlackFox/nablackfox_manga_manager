"""Where the chapters are saved: our block in the meta.json, next to what the site wrote, and old markers in file names."""
import json
import shutil
from pathlib import Path
from unittest import mock

from tests.support import (
    LIBRARY, WebTest, chapters, content, make_manga, manga, meta_of, names, picture, saving_fails, snapshot,
)

ALPHA = LIBRARY / "Alpha"
BOOK = "Book Chapters 1-3"
META = {"id": 5, "title": {"english": "The Book", "japanese": "本"}, "tags": [{"id": 1, "type": "tag", "name": "glasses"}],
        "something new": {"from": ["the site", 1.5, None]}}


class MarksTest(WebTest):
  def send(self, path, name=BOOK, **data):
    at = manga("Alpha", name)
    return self.ok("/api/edit/" + path + at, {"version": self.ok("/api/edit" + at)["version"], **data})

  def refuse(self, status, says, path, name=BOOK, **data):
    before, at = snapshot(), manga("Alpha", name)
    self.refused(status, "/api/edit/" + path + at, {"version": self.ok("/api/edit" + at)["version"], **data}, says)
    self.assertEqual(before, snapshot())

  def shown(self, name=BOOK):
    """The chapter of every page, like the reader shows it."""
    return [page["chapter"] for page in self.ok("/api/manga" + manga("Alpha", name))["pages"]]

  def test_both_kinds_look_the_same(self):
    starts = {1: "1", 3: "2", 4: "2-5", 5: "3"}
    make_manga("Alpha", "Old Chapters 1-3", 6, starts)
    make_manga("Alpha", "New Chapters 1-3", 6, starts, saved=True)
    self.assertEqual([1, None, 2, 2.5, 3, None], self.shown("Old Chapters 1-3"))
    self.assertEqual(self.shown("Old Chapters 1-3"), self.shown("New Chapters 1-3"))
    self.assertEqual([], self.ok("/api/admin/names")["found"])

  def test_every_change_keeps_the_rest_of_the_file(self):
    for saved in (False, True):
      with self.subTest(saved=saved):
        name = f"{saved} Chapters 1-3"
        book = make_manga("Alpha", name, 8, (1, 3, 5), meta=META, saved=saved)
        self.send("marker/run", name, chapter=2, start=4)
        self.assertEqual({1: 1, 4: 2, 5: 3}, chapters(book))
        self.ok("/api/chapter/mark" + manga("Alpha", name), {"index": 6, "sub": True})
        self.assertEqual({1: 1, 4: 2, 5: 3, 7: 3.5}, chapters(book))
        self.send("delete/run", name, numbers=[2, 4])
        self.assertEqual({1: 1, 3: 3, 5: 3.5}, chapters(book))
        self.send("kind/run", name, chapter=3.5, sub=False)
        book = ALPHA / f"{saved} Chapters 1-4"
        self.assertEqual({1: 1, 3: 3, 5: 4}, chapters(book))
        self.assertEqual(META, {key: value for key, value in meta_of(book).items() if key != "manga_manager"})
        self.assertEqual([1, 3, 5, 6, 7, 8], [int(page.split("/")[1]) for page in content(book).values()])

  def test_the_block_counts(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3, 5), meta={"manga_manager": {"later": 1, "chapters": [{"chapter": 1, "page": 2}]}})
    self.assertEqual([None, 1, None, None, None, None], self.shown())
    self.send("marker/run", chapter=2, start=3)
    self.assertEqual({2: 1, 3: 2}, chapters(book))
    self.assertEqual(1, meta_of(book)["manga_manager"]["later"])

  def test_strange_values(self):
    book = make_manga("Alpha", BOOK, 6)
    good, bad = {"chapter": 2.0, "page": 3}, [
        None, 7, {}, {"chapter": 1}, {"page": 1}, {"chapter": True, "page": 1}, {"chapter": 1, "page": True}, {"chapter": 0, "page": 1},
        {"chapter": 2.3, "page": 1}, {"chapter": 2.55, "page": 1}, {"chapter": "1", "page": 1}, {"chapter": 1, "page": 1.0}, {"chapter": -1, "page": 1},
        {"chapter": float("nan"), "page": 1}, {"chapter": float("inf"), "page": 1}, {"chapter": 10 ** 400, "page": 1}, {"chapter": 9, "page": 99},
    ]
    (book / "meta.json").write_text(json.dumps({"manga_manager": {"chapters": [*bad, good, {"chapter": 5, "page": 3}]}}), encoding="utf-8")
    self.assertEqual([None, None, 2, None, None, None], self.shown())
    for block in (None, [], "x", {}, {"chapters": None}, {"chapters": {"1": 1}}):
      (book / "meta.json").write_text(json.dumps({"id": 1, "manga_manager": block}), encoding="utf-8")
      self.assertEqual([None] * 6, self.shown())

  def test_broken_file_is_not_overwritten(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3, 5))
    make_manga("Alpha", "New", 1)
    (book / "meta.json").write_text('{"id": 5, ', encoding="utf-8")
    self.assertEqual([1, None, 2, None, 3, None], self.shown())
    for path, data in (("marker/run", {"chapter": 2, "start": 4}), ("kind/run", {"chapter": 2, "sub": True}), ("delete/run", {"numbers": [2]}),
                       ("chapters/run", {"action": "add", "names": ["New"]})):
      self.refuse(500, "meta.json is broken", path, **data)

  def test_saving_fails(self):
    make_manga("Alpha", "New", 3)                # not as long as chapter 1, so replacing it moves the other chapters
    for saved in (False, True):
      name = f"{saved} Chapters 1-3"
      make_manga("Alpha", name, 6, (1, 3, 5), meta=META, saved=saved)
      with saving_fails():
        for path, data in (("marker/run", {"chapter": 2, "start": 4}), ("kind/run", {"chapter": 2, "sub": True}), ("delete/run", {"numbers": [2]}),
                           ("chapters/run", {"action": "insert", "names": ["New"], "chapter": 2}),
                           ("chapters/run", {"action": "replace", "names": ["New"], "chapter": 1})):
          self.refuse(500, "the disk is full", path, name, **data)

  def test_saving_the_ids_fails(self):
    """As many pages as before: no chapter moves, so only the gallery ids are new."""
    make_manga("Alpha", "Same", 2, meta={"id": 9})
    make_manga("Alpha", BOOK, 6, (1, 3, 5), meta=META, saved=True)
    data = {"action": "replace", "names": ["Same"], "chapter": 2}
    with saving_fails():
      self.refuse(500, "the disk is full", "chapters/run", **data)
    self.send("chapters/run", **data)
    self.assertEqual(([5, 9], {1: 1, 3: 2, 5: 3}), (meta_of(ALPHA / BOOK)["ids"], chapters(ALPHA / BOOK)))
    self.assertEqual(["Same/1", "Same/2"], [content(ALPHA / BOOK)[page] for page in ("0003.png", "0004.png")])

  def test_wrong_page_count_is_undone(self):
    book, copy = make_manga("Alpha", BOOK, 6, (1, 3, 5), meta=META, saved=True), shutil.copy2
    make_manga("Alpha", "New", 3)
    at = manga("Alpha", BOOK)
    data = {"version": self.ok("/api/edit" + at)["version"], "action": "insert", "names": ["New"], "chapter": 2}
    before = snapshot()

    def copy_and_disturb(source, target):
      (book / "extra.png").write_bytes(b"somebody else puts a picture here")
      return copy(source, target)

    with mock.patch("shutil.copy2", copy_and_disturb):
      self.refused(500, "/api/edit/chapters/run" + at, data, "Expected 9 images but found 10. Everything was rolled back.")
    (book / "extra.png").unlink()
    self.assertEqual(before, snapshot())

  def test_old_file_comes_back(self):
    make_manga("Alpha", BOOK, 6, (1, 3, 5), meta=META, saved=True)
    make_manga("Alpha", "New", 2)
    with mock.patch.object(Path, "rmdir", side_effect=OSError("the folder is in use")):          # the last step, after saving
      self.refuse(500, "the folder is in use", "chapters/run", action="insert", names=["New"], chapter=2)

  def test_old_tab_is_refused(self):
    make_manga("Alpha", BOOK, 6, (1, 3, 5), saved=True)
    at = manga("Alpha", BOOK)
    version = self.ok("/api/edit" + at)["version"]
    pages = [page for page in names(ALPHA / BOOK) if page != "meta.json"]
    self.send("marker/run", chapter=2, start=4)
    self.assertEqual([None, 2], self.shown()[2:4])
    self.assertEqual(pages, [page for page in names(ALPHA / BOOK) if page != "meta.json"])        # no page was renamed
    self.refused(409, "/api/edit/marker/run" + at, {"version": version, "chapter": 2, "start": 3}, "Reload the page and try again.")

  def test_convert(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3, 5), meta=META, saved=True)
    (book / "0002.png").unlink()
    (book / "0000.png").write_bytes(picture("first"))
    (book / "01x.png").write_bytes(picture("odd"))                 # not a page name, so everything is numbered again
    before = self.shown()
    self.ok("/api/admin/convert", {})
    self.job()
    self.assertEqual([f"000{number}.webp" for number in range(1, 8)] + ["meta.json"], names(book))
    self.assertEqual(before, self.shown())
    self.assertEqual({1, 2, 3}, set(chapters(book).values()))

  def test_convert_only_adds_zeros(self):
    """Three digits become four. A page that is missing stays missing, so every page keeps its number and its chapter."""
    for saved in (False, True):
      with self.subTest(saved=saved):
        book = make_manga("Alpha", f"{saved} Chapters 1-3", 6, (1, 3, 5), meta=META, width=3, saved=saved)
        (book / "002.png").unlink()
        self.ok("/api/admin/convert", {})
        self.job()
        self.assertEqual(["0001.webp", "0003.webp", "0004.webp", "0005.webp", "0006.webp", "meta.json"], names(book))
        self.assertEqual({1: 1, 3: 2, 5: 3}, chapters(book))

  def test_convert_counts_again(self):
    """Adding zeros is not enough: a page 0, two files for one name, or two chapters on one page."""
    zero = make_manga("Alpha", "Zero", 2, width=3)
    (zero / "000.png").write_bytes(picture("first"))
    same = make_manga("Alpha", "Same", 2, width=3)
    (same / "01.png").write_bytes(picture("second one"))
    two = make_manga("Alpha", "Two", 2, (1, 2), width=3)
    (two / "002-chapter3.png").write_bytes(picture("third"))
    self.ok("/api/admin/convert", {})
    self.job()
    for book in (zero, same, two):
      self.assertEqual(["0001.webp", "0002.webp", "0003.webp"], [name for name in names(book) if name != "meta.json"])
    self.assertEqual({1: 1, 2: 2, 3: 3}, chapters(two))

  def test_manga_without_chapters_gets_no_file(self):
    plain = make_manga("Alpha", "Plain", 3, width=1)
    self.ok("/api/admin/convert", {})
    self.job()
    self.send("delete/run", "Plain", numbers=[2])
    self.assertEqual(["0001.webp", "0002.webp"], names(plain))

  def test_merge_old_and_new(self):
    make_manga("Alpha", "One Chapters 1-2", 3, {1: "1", 2: "1-5", 3: "2"}, meta={"id": 1}, saved=True)
    make_manga("Alpha", "Two Chapters 1-2", 2, (1, 2), meta={"id": 2})
    self.ok("/api/merge/run?a=Alpha", {"names": ["One Chapters 1-2", "Two Chapters 1-2"]})
    merged = ALPHA / "One Chapters 1-4"
    self.assertEqual(({1: 1, 2: 1.5, 3: 2, 4: 3, 5: 4}, [1, 2]), (chapters(merged), meta_of(merged)["ids"]))

  def test_two_chapters_on_one_page(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3))
    (book / "0003-chapter3.jpg").write_bytes(picture("twice", "JPEG"))
    before = snapshot()
    self.refused(409, "/api/chapter/mark" + manga("Alpha", BOOK), {"index": 5}, "both start at page 3")
    self.refuse(409, "both start at page 3", "marker/run", chapter=1, start=2)
    self.assertEqual(before, snapshot())
