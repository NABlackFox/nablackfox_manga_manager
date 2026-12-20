"""Putting the chapters in another order: the numbers stay, the pages move between them."""
from tests.support import (
    ENTER, ESC, LIBRARY, TerminalTest, WebTest, chapters, content, make_manga, manga, meta_of, picture, rename_fails_at, saving_fails, snapshot,
)

ALPHA = LIBRARY / "Alpha"
BOOK = "Book Chapters 1-3"


def pages(folder):
  """The pages in reading order, by the number they had when the manga was made."""
  return [int(page.split("/")[1]) for page in content(folder).values()]


class RearrangeWebTest(WebTest):
  def edit(self, step, name, *order):
    return self.ok(*self.edit_request("rearrange/" + step, name, order=list(order)))

  def refuse(self, status, says, name, order):
    before = snapshot()
    self.refused(status, *self.edit_request("rearrange/run", name, order=order), says)
    self.assertEqual(before, snapshot())

  def view(self, name):
    return self.ok("/api/edit" + manga("Alpha", name))["rearrange"]

  def test_full_and_sub(self):
    """1 is 3 pages long, 1.5 only one. Old file names and a meta.json."""
    for saved in (False, True):
      with self.subTest(saved=saved):
        name = f"{saved} Chapters 1-2"
        book = make_manga("Alpha", name, 6, {1: "1", 4: "1-5", 5: "2"}, meta={"id": 5, "title": {"english": "x"}}, saved=saved)
        before = snapshot()
        self.assertEqual({"lines": ["Chapter 1.5 (page 4) becomes chapter 1 (page 1)", "Chapter 1 (pages 1-3) becomes chapter 1.5 (pages 2-4)"],
                          "old_names": 0 if saved else 3}, self.edit("plan", name, 1.5, 1, 2))
        self.assertEqual(before, snapshot())
        self.assertEqual({"name": name, "warning": ""}, self.edit("run", name, 1.5, 1, 2))
        self.assertEqual(([4, 1, 2, 3, 5, 6], {1: 1, 2: 1.5, 5: 2}), (pages(book), chapters(book)))
        self.assertEqual((5, {"english": "x"}), (meta_of(book)["id"], meta_of(book)["title"]))
        self.edit("run", name, 1.5, 1, 2)                      # and back
        self.assertEqual(([1, 2, 3, 4, 5, 6], {1: 1, 4: 1.5, 5: 2}), (pages(book), chapters(book)))

  def test_whole_new_order(self):
    book = make_manga("Alpha", BOOK, 7, {1: "0", 2: "1", 4: "2", 5: "3"}, saved=True)
    self.assertEqual(["Chapter 3 (pages 5-7) becomes chapter 0 (pages 1-3)", "Chapter 1 stays chapter 1, pages 2-3 become pages 4-5",
                      "Chapter 0 (page 1) becomes chapter 2 (page 6)", "Chapter 2 (page 4) becomes chapter 3 (page 7)"],
                     self.edit("plan", BOOK, 3, 1, 0, 2)["lines"])
    self.edit("run", BOOK, 3, 1, 0, 2)
    self.assertEqual(([5, 6, 7, 2, 3, 1, 4], {1: 0, 4: 1, 6: 2, 7: 3}), (pages(book), chapters(book)))

  def test_last_chapter_becomes_the_prologue(self):
    """The prologue was merged as the last chapter: one change puts it in front, then it can be made the prologue."""
    make_manga("Alpha", "Old Chapters 1-5", 5, (1, 2, 3, 4, 5), saved=True)
    self.edit("run", "Old Chapters 1-5", 5, 1, 2, 3, 4)
    self.ok(*self.edit_request("new/run", "Old Chapters 1-5", index=0))
    book = ALPHA / "Old Chapters 1-4"
    self.assertEqual(([5, 1, 2, 3, 4], {1: 0, 2: 1, 3: 2, 4: 3, 5: 4}), (pages(book), chapters(book)))

  def test_pages_that_stay(self):
    """Pages before the first chapter, a missing page number, a picture that is not a page, and three digits."""
    book = make_manga("Alpha", "Plain", 7, {2: "1", 5: "2"}, width=3)
    (book / "003.png").unlink()
    (book / "cover.png").write_bytes(picture("Cover/99"))
    self.edit("run", "Plain", 2, 1)
    self.assertEqual({"0001.png": "Plain/1", "0002.png": "Plain/5", "0004.png": "Plain/6", "0005.png": "Plain/7", "0006.png": "Plain/2",
                      "0007.png": "Plain/4", "cover.png": "Cover/99"}, content(book))
    self.assertEqual({2: 1, 6: 2}, chapters(book))

  def test_same_length_and_other_image_types(self):
    book = make_manga("Alpha", "Same", 2, (1, 2), saved=True)
    (book / "0002.png").rename(book / "0002.jpg")
    self.edit("run", "Same", 2, 1)
    self.assertEqual({"0001.jpg": "Same/2", "0002.png": "Same/1"}, content(book))
    self.assertEqual({1: 1, 2: 2}, chapters(book))

  def test_shown(self):
    make_manga("Alpha", BOOK, 4, {1: "1", 3: "2", 4: "3"})
    self.assertEqual({"problem": "", "chapters": [{"chapter": 1, "first": 1, "last": 2, "pages": 2}, {"chapter": 2, "first": 3, "last": 3, "pages": 1},
                                                  {"chapter": 3, "first": 4, "last": 4, "pages": 1}]}, self.view(BOOK))
    make_manga("Alpha", "None", 2)
    make_manga("Alpha", "One", 2, (1,))
    self.assertEqual((None, None), (self.view("None"), self.view("One")))
    self.refuse(409, "needs at least two chapters", "One", [1])

  def test_unclear_chapters(self):
    make_manga("Alpha", BOOK, 4, {1: "1", 3: "3"})
    make_manga("Alpha", "Early", 4, {1: "2", 3: "1"})
    make_manga("Alpha", "Twice", 4, {1: "1", 2: "2", 3: "2"})
    double = make_manga("Alpha", "Double", 4, (1, 3))
    (double / "0002.jpg").write_bytes(picture("double", "JPEG"))
    for name, says in ((BOOK, "Chapter 2 has no start page."), ("Early", "Chapter 1 starts after chapter 2."),
                       ("Twice", "Chapter 2 has more than one marker."), ("Double", "Page 2 exists more than once")):
      self.assertEqual([], self.view(name)["chapters"])
      self.assertIn(says, self.view(name)["problem"])
      self.refuse(409, says, name, [2, 1])

  def test_wrong_order(self):
    make_manga("Alpha", BOOK, 6, (1, 3, 5))
    for status, says, order in ((400, "Choose the new order", None), (400, "Choose the new order", [2, "1", 3]), (400, "Choose the new order", [2, True, 3]),
                                (409, "Chapter 3 is missing", [2, 1]), (409, "Chapter 2 is in the new order more than once.", [2, 2, 1, 3]),
                                (409, "There is no chapter 4", [2, 1, 3, 4]), (409, "already have", [1, 2, 3])):
      self.refuse(status, says, BOOK, order)

  def test_undo(self):
    make_manga("Alpha", BOOK, 6, (1, 2, 5))
    with rename_fails_at("0004.png"):
      self.refuse(500, "Could not change the order (the file is in use). Everything was rolled back.", BOOK, [3, 2, 1])
    with saving_fails():
      self.refuse(500, "the disk is full", BOOK, [3, 2, 1])

  def test_changed_meanwhile(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3, 5))
    old = self.edit_request("rearrange/run", BOOK, order=[2, 1, 3])
    (book / "0006.png").unlink()
    self.refused(409, *old, "Reload the page and try again.")


class RearrangeTerminalTest(TerminalTest):
  def test_new_order(self):
    book = make_manga("Alpha", BOOK, 6, {1: "1", 3: "2", 4: "2-5", 5: "3"})
    make_manga("Alpha", "Single", 2)                           # not in the list
    self.author("Alpha", "3", "2", "1" + ENTER, "x" + ENTER, "3 1" + ENTER, "3-1" + ENTER, "1-3" + ENTER, "3 1-2.5" + ENTER, "y", ENTER, ESC)
    self.assertShown("Enter a chapter from 1 to 3.", "Chapter 2 is missing in the new order.", '"3-1" is not a valid range.', "already have",
                     "Chapter 3 (pages 5-6) becomes chapter 1 (pages 1-2)", "4 file names will lose", "The chapters are in the new order.")
    self.assertEqual(([5, 6, 1, 2, 3, 4], {1: 1, 3: 2, 5: 2.5, 6: 3}), (pages(book), chapters(book)))

  def test_cancel_undo_and_nothing(self):
    make_manga("Alpha", "Single", 2, (1,))
    self.author("Alpha", "3", "2", ENTER, ESC)
    self.assertShown("No manga with at least two chapters found.")
    make_manga("Alpha", BOOK, 6, (1, 3, 5))
    make_manga("Alpha", "Gap", 4, {1: "1", 3: "3"})
    before = snapshot()
    self.author("Alpha", "3", "2", "2" + ENTER, ENTER, "1" + ENTER, "2 1 3" + ENTER, "n", ESC, ESC, ESC)
    self.assertShown("Chapter 2 has no start page.")
    with rename_fails_at("0003.png"):
      self.author("Alpha", "3", "2", "1" + ENTER, "2 1 3" + ENTER, "y", ENTER, ESC)
    self.assertShown("Failed: the file is in use", "Everything was rolled back.")
    self.assertEqual(before, snapshot())
