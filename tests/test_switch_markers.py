"""Admin > Move old chapter markers into meta.json. One time only: delete this file together with the function."""
import json

from tests.support import (
    ENTER, ESC, LIBRARY, TerminalTest, chapters, content, make_manga, meta_of, names, picture, rename_fails_at, saving_fails, snapshot,
)

META = {"id": 5, "title": {"english": "T"}, "tags": []}


class SwitchMarkersTest(TerminalTest):
  def test_switch(self):
    old = make_manga("Alpha", "Old Chapters 1-2", 5, {1: "1", 3: "1-5", 4: "2"}, meta=META)
    bare = make_manga("Beta", "Bare", 2, (1, 2))
    make_manga("Alpha", "Plain", 2)
    make_manga("Alpha", "New", 2, (1,), saved=True)
    pages, before = list(content(old).values()), snapshot()
    for key in ("n", ESC):
      self.admin("5", key)
      self.assertEqual(before, snapshot())
    self.assertShown("Alpha / Old Chapters 1-2", "Beta / Bare", "Switch these 2 manga?")
    self.assertNotIn("Plain", self.shown)
    self.admin("5", "y", ENTER)
    self.assertShown("Switched: 2", "Skipped: 0")
    self.assertEqual(({1: 1, 3: 1.5, 4: 2}, pages), (chapters(old), list(content(old).values())))
    self.assertEqual(META, {key: value for key, value in meta_of(old).items() if key != "manga_manager"})
    self.assertEqual((["001.png", "002.png", "meta.json"], {1: 1, 2: 2}), (names(bare), chapters(bare)))
    self.assertEqual(["001.png", "002.png"], names(LIBRARY / "Alpha" / "Plain"))
    after = snapshot()
    self.admin("5", ENTER)
    self.assertShown("Nothing to switch.")
    self.assertEqual(after, snapshot())

  def test_problems_are_skipped(self):
    broken, taken, twice = (make_manga("Alpha", name, 3, (1, 3)) for name in ("Broken", "Taken", "Twice"))
    (broken / "meta.json").write_text("{", encoding="utf-8")
    (taken / "003.png").write_bytes(picture("in the way"))
    (twice / "003-chapter5.jpg").write_bytes(picture("twice", "JPEG"))
    before = snapshot()
    self.admin("5", "y", ENTER)
    self.assertShown("meta.json is broken", "003.png already exists", "both start at page 3", "Switched: 0", "Skipped: 3")
    self.assertEqual(before, snapshot())
    good = make_manga("Alpha", "Good", 3, (1, 3))
    self.admin("5", "y", ENTER)
    self.assertShown("Switched: 1", "Skipped: 3")
    self.assertEqual({1: 1, 3: 2}, chapters(good))

  def test_undo(self):
    make_manga("Alpha", "Book", 3, (1, 3), meta=META)
    before = snapshot()
    with rename_fails_at("003.png"):
      self.admin("5", "y", ENTER)
    self.assertShown("the file is in use", "Skipped: 1")
    self.assertEqual(before, snapshot())
    with saving_fails():
      self.admin("5", "y", ENTER)
    self.assertShown("the disk is full")
    self.assertEqual(before, snapshot())

  def test_finishes_what_was_interrupted(self):
    book = make_manga("Alpha", "Book", 5, (1, 3, 5))
    (book / "meta.json").write_text(json.dumps({"manga_manager": {"chapters": [{"chapter": n, "page": p} for n, p in ((1, 1), (2, 3), (3, 5))]}}),
                                    encoding="utf-8")
    (book / "001-chapter1.png").rename(book / "001.png")           # the computer stopped after the first file
    self.admin("5", "y", ENTER)
    self.assertEqual({1: 1, 3: 2, 5: 3}, chapters(book))
    self.assertEqual([f"Book/{page}" for page in range(1, 6)], list(content(book).values()))
