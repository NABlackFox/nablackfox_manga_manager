"""Sub chapters (2.5, 2.6 ...): making them, and everything else that has to leave them right."""
from tests.support import (
    ENTER, ESC, LIBRARY, TerminalTest, WebTest, content, make_manga, manga, names, picture, rename_fails_at, snapshot,
)

ALPHA = LIBRARY / "Alpha"


def markers(name):
  """The chapter markers of a manga in page order, like "1 2 2-5 3"."""
  return " ".join(file.split("-chapter")[1].split(".")[0] for file in names(ALPHA / name) if "-chapter" in file)


class SubWebTest(WebTest):
  def edit(self, path, name, **data):
    at = manga("Alpha", name)
    return self.ok("/api/edit/" + path + at, {"version": self.ok("/api/edit" + at)["version"], **data})

  def refuse(self, says, path, name, status=409, **data):
    before, at = snapshot(), manga("Alpha", name)
    self.refused(status, "/api/edit/" + path + at, {"version": self.ok("/api/edit" + at)["version"], **data}, says)
    self.assertEqual(before, snapshot())

  def kind(self, name, chapter, sub):
    """Make it a sub or full chapter. Returns (its new number, the new folder name)."""
    before = snapshot()
    plan = self.edit("kind/plan", name, chapter=chapter, sub=sub)
    self.assertEqual(before, snapshot())
    result = self.edit("kind/run", name, chapter=chapter, sub=sub)
    self.assertEqual((plan["name"] or name, ""), (result["name"], result["warning"]))
    return plan["number"], result["name"]

  def mark(self, name, page, sub=True):
    data = {"index": page - 1, "sub": sub}
    plan = self.ok("/api/chapter/plan" + manga("Alpha", name), data)
    self.assertEqual(plan, self.ok("/api/chapter/mark" + manga("Alpha", name), data))
    return plan


class KindTest(SubWebTest):
  def test_example_and_back(self):
    book = make_manga("Alpha", "Book Chapters 1-5", 10, (1, 3, 5, 7, 9))
    pages = list(content(book).values())
    self.assertEqual((2.5, "Book Chapters 1-4"), self.kind("Book Chapters 1-5", 3, True))
    self.assertEqual("1 2 2-5 3 4", markers("Book Chapters 1-4"))
    self.assertEqual((2.6, "Book Chapters 1-3"), self.kind("Book Chapters 1-4", 3, True))
    self.assertEqual("1 2 2-5 2-6 3", markers("Book Chapters 1-3"))
    self.assertEqual((3, "Book Chapters 1-4"), self.kind("Book Chapters 1-3", 2.5, False))
    self.assertEqual("1 2 3 3-5 4", markers("Book Chapters 1-4"))
    self.assertEqual((4, "Book Chapters 1-5"), self.kind("Book Chapters 1-4", 3.5, False))
    self.assertEqual("1 2 3 4 5", markers("Book Chapters 1-5"))
    self.assertEqual(pages, list(content(ALPHA / "Book Chapters 1-5").values()))

  def test_later_subs_move_along(self):
    make_manga("Alpha", "Book Chapters 1-4", 7, {1: "1", 2: "2", 3: "3", 4: "4", 5: "4-5", 6: "4-6"})
    self.assertEqual([["003-chapter3.png", "003-chapter2-5.png"], ["004-chapter4.png", "004-chapter3.png"], ["005-chapter4-5.png", "005-chapter3-5.png"],
                      ["006-chapter4-6.png", "006-chapter3-6.png"]], self.edit("kind/plan", "Book Chapters 1-4", chapter=3, sub=True)["renames"])
    self.kind("Book Chapters 1-4", 3, True)
    self.assertEqual("1 2 2-5 3 3-5 3-6", markers("Book Chapters 1-3"))

  def test_one_full_chapter_left(self):
    make_manga("Alpha", "Book Chapters 1-2", 2, (1, 2))
    self.assertEqual((1.5, "Book Chapters 1-1"), self.kind("Book Chapters 1-2", 2, True))
    self.assertTrue(self.ok("/api/edit" + manga("Alpha", "Book Chapters 1-1"))["merged"])
    self.assertEqual([], self.ok("/api/admin/names")["found"])
    make_manga("Alpha", "Plain", 2, (1, 2))                     # never had the ending
    self.assertEqual((1.5, "Plain"), self.kind("Plain", 2, True))

  def test_refused(self):
    name = "Book Chapters 1-4"
    book = make_manga("Alpha", name, 12, {1: "1", 2: "2", 3: "2-5", 4: "2-6", 5: "2-7", 6: "2-8", 7: "2-9", 8: "3", 9: "4", 10: "4-5"})
    for says, chapter, sub in (("Chapter 1 is the first one.", 1, True), ("Chapter 4 has sub chapters of its own (4.5).", 4, True),
                               ("Chapter 2 already has 5 sub chapters (2.5 to 2.9).", 3, True), ("already is a sub chapter", 2.5, True),
                               ("already is a full chapter", 3, False)):
      self.refuse(says, "kind/run", name, chapter=chapter, sub=sub)
    for says, data in (("Choose a chapter.", {"sub": True}), ("does not exist", {"chapter": 2.4, "sub": True}), ("full chapter or sub", {"chapter": 3})):
      self.refuse(says, "kind/run", name, 400, **data)
    (book / "002-chapter2.png").rename(book / "002.png")
    self.refuse("Chapter 2 has no marker.", "kind/run", name, chapter=2, sub=True)
    (book / "012.png").rename(book / "012-chapter1.png")
    self.refuse("Chapter 1 has more than one marker.", "kind/run", name, chapter=4.5, sub=False)

  def test_chapter_before_has_no_marker(self):
    make_manga("Alpha", "Book Chapters 1-3", 3, {1: "1", 3: "3"})
    self.refuse("Chapter 2 has no marker.", "kind/run", "Book Chapters 1-3", chapter=3, sub=True)
    make_manga("Alpha", "Gap Chapters 1-3", 4, {1: "1", 2: "2-5", 3: "2-6", 4: "3"})
    self.assertEqual((2, "Gap Chapters 1-3"), self.kind("Gap Chapters 1-3", 2.5, False))      # it takes the free place
    self.assertEqual("1 2 2-5 3", markers("Gap Chapters 1-3"))

  def test_wrong_order(self):
    make_manga("Alpha", "Book Chapters 1-3", 3, {1: "2", 2: "1", 3: "3"})
    self.refuse("Chapter 1 starts after chapter 2.", "kind/run", "Book Chapters 1-3", chapter=3, sub=True)

  def test_rename_fails_and_name_taken(self):
    make_manga("Alpha", "Book Chapters 1-3", 3, (1, 2, 3))
    with rename_fails_at("003-chapter2.png"):
      self.refuse("Could not rename the pages", "kind/run", "Book Chapters 1-3", 500, chapter=2, sub=True)
    with rename_fails_at("Book Chapters 1-2"):
      result = self.edit("kind/run", "Book Chapters 1-3", chapter=3, sub=True)
    self.assertEqual(("Book Chapters 1-3", "The chapters were changed, but the folder could not be renamed (the file is in use)."),
                     (result["name"], result["warning"]))
    self.assertEqual("1 2 2-5", markers("Book Chapters 1-3"))
    make_manga("Alpha", "Two Chapters 1-2", 2, (1, 2))
    (ALPHA / "Two Chapters 1-1").mkdir()
    plan = self.edit("kind/plan", "Two Chapters 1-2", chapter=2, sub=True)
    self.assertEqual((None, "Two Chapters 1-1"), (plan["name"], plan["taken"]))
    self.assertEqual("Two Chapters 1-2", self.kind("Two Chapters 1-2", 2, True)[1])


class MarkTest(SubWebTest):
  """The reader's + Chapter button with "Sub chapter"."""

  def test_behind_and_in_front(self):
    make_manga("Alpha", "Book Chapters 1-3", 12, (1, 4, 10))
    self.assertEqual({"chapter": 2.5, "lines": ["Page 7 becomes Chapter 2.5"], "inside": True, "name": "Book Chapters 1-3", "warning": ""},
                     self.mark("Book Chapters 1-3", 7))
    self.assertEqual(["Page 8 becomes Chapter 2.6"], self.mark("Book Chapters 1-3", 8)["lines"])
    self.assertEqual(["Page 5 becomes Chapter 2.5", "Chapter 2.5 becomes Chapter 2.6", "Chapter 2.6 becomes Chapter 2.7"],
                     self.mark("Book Chapters 1-3", 5)["lines"])
    self.assertEqual(3.5, self.mark("Book Chapters 1-3", 12)["chapter"])
    self.assertEqual("1 2 2-5 2-6 2-7 3 3-5", markers("Book Chapters 1-3"))
    self.assertEqual({"chapter": 3, "lines": ["Page 6 is inside Chapter 2.5; the new chapter goes right after it", "Page 6 becomes Chapter 3",
                                              "Chapter 3 becomes Chapter 4", "Chapter 2.6 becomes Chapter 3.5", "Chapter 2.7 becomes Chapter 3.6",
                                              'The folder becomes "Book Chapters 1-4"'],
                      "inside": True, "name": "Book Chapters 1-4", "warning": ""}, self.mark("Book Chapters 1-3", 6, sub=False))
    self.assertEqual("1 2 2-5 3 3-5 3-6 4 4-5", markers("Book Chapters 1-4"))

  def test_first_markers(self):
    make_manga("Alpha", "Plain", 3)
    self.refused(409, "/api/chapter/plan" + manga("Alpha", "Plain"), {"index": 0, "sub": True}, "A sub chapter needs a full chapter before it.")
    self.assertEqual({"chapter": 1.5, "lines": ["Page 1 becomes Chapter 1", "Page 3 becomes Chapter 1.5"], "inside": False, "name": "Plain", "warning": ""},
                     self.mark("Plain", 3))
    self.assertEqual("1 1-5", markers("Plain"))

  def test_no_more_than_five(self):
    make_manga("Alpha", "Book", 8, (1,))
    for page in range(2, 7):
      self.mark("Book", page)
    before = snapshot()
    self.refused(409, "/api/chapter/mark" + manga("Alpha", "Book"), {"index": 7, "sub": True}, "Chapter 1 already has 5 sub chapters (1.5 to 1.9).")
    self.assertEqual(before, snapshot())


class OtherFunctionsTest(SubWebTest):
  NAME = "Book Chapters 1-3"

  def setUp(self):
    super().setUp()
    self.book = make_manga("Alpha", self.NAME, 8, {1: "1", 3: "2", 5: "2-5", 6: "2-6", 7: "3"})
    make_manga("Alpha", "New", 1)

  def test_shown(self):
    view = self.ok("/api/edit" + manga("Alpha", self.NAME))
    self.assertEqual([1, 2, 2.5, 2.6, 3], [row["chapter"] for row in view["chapters"]])
    self.assertEqual([1, None, 2, None, 2.5, 2.6, 3, None], [page["chapter"] for page in self.ok("/api/manga" + manga("Alpha", self.NAME))["pages"]])

  def test_move_start(self):
    self.assertEqual([["005-chapter2-5.png", "005.png"], ["004.png", "004-chapter2-5.png"]],
                     self.edit("marker/run", self.NAME, chapter=2.5, start=4)["renames"])
    self.refuse("Chapter 2.6 starts at page 6, so chapter 2.5 must start before it.", "marker/run", self.NAME, chapter=2.5, start=6)
    self.refuse("Chapter 2 starts at page 3, so chapter 2.5 must start after it.", "marker/run", self.NAME, chapter=2.5, start=3)

  def test_merge_keeps_them(self):
    plan = self.ok("/api/merge/plan?a=Alpha", {"names": ["New", self.NAME]})
    self.assertEqual((4, 2, "New Chapters 1-4"), (plan["chapters"], plan["subs"], plan["output_name"]))
    self.ok("/api/merge/run?a=Alpha", {"names": ["New", self.NAME]})
    self.assertEqual("1 2 3 3-5 3-6 4", markers("New Chapters 1-4"))

  def test_add_and_insert(self):
    make_manga("Alpha", "Extra Chapters 1-1", 2, {1: "1", 2: "1-5"})
    self.assertEqual(["Chapter 4: Extra Chapters 1-1 (2 pages with 1 sub chapter, as pages 9-10)", "8 pages become 10 pages in total",
                      "4 chapters and 3 sub chapters in total"], self.edit("chapters/plan", self.NAME, action="add", names=["Extra Chapters 1-1"])["lines"])
    self.edit("chapters/run", self.NAME, action="insert", names=["Extra Chapters 1-1"], chapter="2")
    self.assertEqual("1 2 2-5 3 3-5 3-6 4", markers("Book Chapters 1-4"))
    self.edit("chapters/run", "Book Chapters 1-4", action="insert", names=["New"], chapter="4")
    self.assertEqual("1 2 2-5 3 3-5 3-6 4 5", markers("Book Chapters 1-5"))      # in front of 4, behind 3.6
    self.assertEqual("New/1", content(ALPHA / "Book Chapters 1-5")["009-chapter4.png"])

  def test_replace(self):
    self.assertEqual("Chapter 2: pages 3-4 (2 pages) are taken out", self.edit("chapters/plan", self.NAME, action="replace", names=["New"], chapter="2")["lines"][0])
    self.refuse("Enter a chapter from 1 to 3.", "chapters/plan", self.NAME, action="replace", names=["New"], chapter="2.7")
    self.refuse("Enter a chapter from 1 to 4.", "chapters/plan", self.NAME, action="insert", names=["New"], chapter="2.5")
    self.edit("chapters/run", self.NAME, action="replace", names=["New"], chapter="2.6")
    self.assertEqual("1 2 2-5 2-6 3", markers(self.NAME))
    self.assertEqual("New/1", content(self.book)["006-chapter2-6.png"])

  def test_delete_pages(self):
    self.assertEqual([2.5], self.edit("delete/plan", self.NAME, numbers=[5])["gone"])
    self.edit("delete/run", self.NAME, numbers=[3, 5])
    self.assertEqual({"001-chapter1.png": 1, "002.png": 2, "003-chapter2.png": 4, "004-chapter2-5.png": 6, "005-chapter3.png": 7, "006.png": 8},
                     {name: int(page.split("/")[1]) for name, page in content(self.book).items()})

  def test_convert(self):
    (self.book / "009.png").write_bytes(picture("more"))
    for file in list(self.book.iterdir()):
      file.rename(file.with_name(file.name[1:]))                # two digits, so every page gets another name
    self.ok("/api/admin/convert", {})
    self.job()
    self.assertEqual("1 2 2-5 2-6 3", markers(self.NAME))
    self.assertIn("005-chapter2-5.webp", names(self.book))

  def test_check_names(self):
    make_manga("Alpha", "Ahead Chapters 1-4", 3, {1: "1", 2: "1-5", 3: "2"})
    make_manga("Alpha", "One Chapters 1-2", 2, {1: "1", 2: "1-5"})
    make_manga("Alpha", "No 5", 3, {1: "1", 2: "1-6", 3: "2"})
    make_manga("Alpha", "Early", 3, {1: "1", 2: "2-5", 3: "2"})
    make_manga("Alpha", "Alone", 2, {1: "1", 2: "2-5"})
    self.assertEqual({
        "Ahead Chapters 1-4": ("Ahead Chapters 1-2", "2 chapters are marked, the name says 4."),
        "One Chapters 1-2": ("One Chapters 1-1", "1 chapter is marked, the name says 2."),
        "No 5": (None, "Chapter 1.5 has no marker."), "Early": (None, "Chapter 2.5 starts before chapter 2."), "Alone": (None, "Chapter 2 has no marker."),
    }, {f["name"]: (f["new_name"], f["why"]) for f in self.ok("/api/admin/names")["found"]})


class SubTerminalTest(TerminalTest):
  def setUp(self):
    super().setUp()
    make_manga("Alpha", "Book Chapters 1-3", 7, {1: "1", 3: "2", 5: "2-5", 7: "3"})
    make_manga("Alpha", "New", 1)

  def test_marker(self):
    self.author("Alpha", "4", "1" + ENTER, "2.6" + ENTER, "2.5" + ENTER, "4" + ENTER, "y", ESC, ESC)
    self.assertShown("2.5", "starts at page 5", "Enter a chapter from 1 to 3.", "Chapter 2.5 will start at page 4.")
    self.assertEqual("1 2 2-5 3", markers("Book Chapters 1-3"))

  def test_counts(self):
    self.author("Alpha", "2", "2 1" + ENTER, ENTER, ESC, ESC)
    self.assertShown("3 chapters, 1 sub chapter", "4 chapter(s) and 1 sub chapter in total")
    self.author("Alpha", "3", "3", "1" + ENTER, "2" + ENTER, "1" + ENTER, "y", ENTER, ESC)
    self.assertShown("chapter 2: pages 003-004", "3 chapters, 1 sub chapter in total.")
    self.assertEqual("1 2 2-5 3", markers("Book Chapters 1-3"))
