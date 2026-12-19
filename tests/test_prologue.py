"""The prologue (chapter 0): making it, and everything else that has to leave it right."""
import json

from tests.support import ENTER, ESC, LIBRARY, TerminalTest, WebTest, chapters, content, make_manga, manga, meta_of, names, snapshot

ALPHA = LIBRARY / "Alpha"


def markers(name):
  """The chapters of a manga in page order, like "0 1 2 2.5"."""
  return " ".join(str(chapter) for _page, chapter in sorted(chapters(ALPHA / name).items()))


class PrologueWebTest(WebTest):
  def edit(self, path, name, **data):
    return self.ok(*self.edit_request(path, name, **data))

  def refuse(self, says, path, name, status=409, **data):
    before = snapshot()
    self.refused(status, *self.edit_request(path, name, **data), says)
    self.assertEqual(before, snapshot())

  def start(self, name, page):
    """Start chapter here. Returns (chapter, lines, folder name)."""
    before = snapshot()
    plan = self.edit("new/plan", name, index=page - 1)
    self.assertEqual(before, snapshot())
    self.assertEqual(plan, self.edit("new/run", name, index=page - 1))
    return plan["chapter"], plan["lines"], plan["name"]


class FirstPageTest(PrologueWebTest):
  """Start chapter here on the first page."""

  def test_no_chapters_yet(self):
    make_manga("Alpha", "Book", 8)
    self.assertEqual((0, ["Page 1 becomes Chapter 0, the prologue"], "Book"), self.start("Book", 1))
    self.assertEqual({1: 0}, chapters(ALPHA / "Book"))
    self.assertEqual((1, ["Page 3 becomes Chapter 1"], "Book"), self.start("Book", 3))
    self.assertEqual((2, "Book Chapters 1-2"), self.start("Book", 6)[::2])
    self.assertEqual({1: 0, 3: 1, 6: 2}, chapters(ALPHA / "Book Chapters 1-2"))
    self.assertEqual((1, ["Page 2 is inside Chapter 0; the new chapter goes right after it", "Page 2 becomes Chapter 1",
                          "Chapters 1-2 become Chapters 2-3", 'The folder becomes "Book Chapters 1-3"'], "Book Chapters 1-3"),
                     self.start("Book Chapters 1-2", 2))
    self.assertEqual("0 1 2 3", markers("Book Chapters 1-3"))

  def test_merged_and_back(self):
    book = make_manga("Alpha", "Book Chapters 1-4", 8, {1: "1", 3: "2", 4: "2-5", 5: "3", 7: "4"})
    pages = list(content(book).values())
    self.assertEqual((0, ["Page 1 becomes Chapter 0, the prologue", "Chapters 2-4 become Chapters 1-3", 'The folder becomes "Book Chapters 1-3"'],
                      "Book Chapters 1-3"), self.start("Book Chapters 1-4", 1))
    self.assertEqual("0 1 1.5 2 3", markers("Book Chapters 1-3"))
    self.assertEqual([], self.ok("/api/admin/names")["found"])
    self.assertEqual((1, ["Page 1 becomes Chapter 1, no longer the prologue", "Chapters 1-3 become Chapters 2-4",
                          'The folder becomes "Book Chapters 1-4"'], "Book Chapters 1-4"), self.start("Book Chapters 1-3", 1))
    self.assertEqual("1 2 2.5 3 4", markers("Book Chapters 1-4"))
    self.assertEqual(pages, list(content(ALPHA / "Book Chapters 1-4").values()))

  def test_few_chapters(self):
    make_manga("Alpha", "Two Chapters 1-2", 2, (1, 2))
    self.assertEqual("Two Chapters 1-1", self.start("Two Chapters 1-2", 1)[2])
    self.assertEqual("Two Chapters 1-2", self.start("Two Chapters 1-1", 1)[2])
    make_manga("Alpha", "One Chapters 1-1", 2, (1,))
    for chapter in (0, 1):
      self.assertEqual((chapter, "One Chapters 1-1"), self.start("One Chapters 1-1", 1)[::2])

  def test_chapter_1_starts_later(self):
    make_manga("Alpha", "Book Chapters 1-2", 6, {3: "1", 5: "2"})
    self.assertEqual((0, ["Page 1 becomes Chapter 0, the prologue"], "Book Chapters 1-2"), self.start("Book Chapters 1-2", 1))
    self.assertEqual({1: 0, 3: 1, 5: 2}, chapters(ALPHA / "Book Chapters 1-2"))

  def test_new_name_is_taken(self):
    make_manga("Alpha", "Book Chapters 1-3", 3, (1, 2, 3))
    (ALPHA / "Book Chapters 1-2").mkdir()
    _chapter, lines, name = self.start("Book Chapters 1-3", 1)
    self.assertEqual(('The folder keeps its name, because "Book Chapters 1-2" already exists', "Book Chapters 1-3"), (lines[-1], name))

  def test_refused(self):
    make_manga("Alpha", "Subs", 4, {1: "1", 2: "1-5", 3: "2"})
    self.refuse("Chapter 1 has sub chapters of its own (1.5)", "new/run", "Subs", index=0)
    make_manga("Alpha", "Later", 4, {2: "0", 3: "1"}, saved=True)
    self.refuse("Chapter 0 already starts at page 2.", "new/run", "Later", index=0)
    make_manga("Alpha", "Book", 4, {1: "0", 3: "1", 4: "2"}, saved=True)
    self.refuse("a prologue has no sub chapters", "new/run", "Book", index=1, sub=True)
    self.refuse("Chapter 0 already starts on this page.", "new/run", "Book", index=0, sub=True)
    self.refuse("Chapter 1 already starts on this page.", "new/run", "Book", index=2)
    self.refuse("a prologue has no sub chapters", "kind/run", "Book", chapter=1, sub=True)
    self.refuse("Chapter 0 is the first one.", "kind/run", "Book", chapter=0, sub=True)


class OtherFunctionsTest(PrologueWebTest):
  NAME = "Book Chapters 1-2"

  def setUp(self):
    super().setUp()
    self.book = make_manga("Alpha", self.NAME, 6, {1: "0", 3: "1", 5: "2"}, saved=True)
    make_manga("Alpha", "New", 1)

  def test_shown(self):
    view = self.ok("/api/edit" + manga("Alpha", self.NAME))
    self.assertEqual([{"chapter": 0, "starts": [1]}, {"chapter": 1, "starts": [3]}, {"chapter": 2, "starts": [5]}], view["chapters"])
    self.assertEqual([0, None, 1, None, 2, None], [page["chapter"] for page in view["pages"]])

  def test_values_that_make_no_sense(self):
    meta = meta_of(self.book)
    meta["manga_manager"]["chapters"] = [{"chapter": value, "page": page} for page, value in enumerate((0, 0.5, -1, False, 1), start=1)]
    (self.book / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    self.assertEqual([0, None, None, None, 1, None], [page["chapter"] for page in self.ok("/api/edit" + manga("Alpha", self.NAME))["pages"]])

  def test_move_start(self):
    self.edit("marker/run", self.NAME, chapter=0, start=2)
    self.assertEqual({2: 0, 3: 1, 5: 2}, chapters(self.book))
    self.refuse("Chapter 1 starts at page 3, so chapter 0 must start before it.", "marker/run", self.NAME, chapter=0, start=3)

  def test_old_file_names(self):
    old = make_manga("Alpha", "Old", 4, {1: "0", 3: "1"}, width=3)
    self.assertEqual([0, None, 1, None], [page["chapter"] for page in self.ok("/api/edit" + manga("Alpha", "Old"))["pages"]])
    self.edit("marker/run", "Old", chapter=1, start=2)
    self.assertEqual({1: 0, 2: 1}, chapters(old))

  def test_merge(self):
    plan = self.ok("/api/merge/plan?a=Alpha", {"names": [self.NAME, "New"]})
    self.assertEqual((3, "Book Chapters 1-3"), (plan["chapters"], plan["output_name"]))
    self.ok("/api/merge/run?a=Alpha", {"names": [self.NAME, "New"]})
    self.assertEqual({1: 0, 3: 1, 5: 2, 7: 3}, chapters(ALPHA / "Book Chapters 1-3"))

  def test_merge_not_first(self):
    self.ok("/api/merge/run?a=Alpha", {"names": ["New", self.NAME]})
    self.assertEqual("1 2 3 4", markers("New Chapters 1-4"))

  def test_add(self):
    make_manga("Alpha", "Extra", 3, {1: "0", 2: "1"}, saved=True)
    self.edit("chapters/run", self.NAME, action="add", names=["Extra"])
    self.assertEqual("0 1 2 3 4", markers("Book Chapters 1-4"))

  def test_insert(self):
    self.refuse("Enter a chapter from 1 to 3.", "chapters/plan", self.NAME, action="insert", names=["New"], chapter="0")
    self.edit("chapters/run", self.NAME, action="insert", names=["New"], chapter="1")
    self.assertEqual({1: 0, 3: 1, 4: 2, 6: 3}, chapters(ALPHA / "Book Chapters 1-3"))
    self.assertEqual("New/1", content(ALPHA / "Book Chapters 1-3")["0003.png"])

  def test_replace(self):
    self.refuse("Enter a chapter from 0 to 2.", "chapters/plan", self.NAME, action="replace", names=["New"], chapter="3")
    self.edit("chapters/run", self.NAME, action="replace", names=["New"], chapter="0")
    self.assertEqual({1: 0, 2: 1, 4: 2}, chapters(self.book))
    self.assertEqual("New/1", content(self.book)["0001.png"])

  def test_delete_pages(self):
    self.edit("delete/run", self.NAME, numbers=[1])
    self.assertEqual({1: 0, 2: 1, 4: 2}, chapters(self.book))
    self.assertEqual([0], self.edit("delete/plan", self.NAME, numbers=[1])["gone"])
    self.edit("delete/run", self.NAME, numbers=[1])
    self.assertEqual({1: 1, 3: 2}, chapters(self.book))

  def test_convert(self):
    for file in self.book.glob("*.png"):
      file.rename(file.with_name(file.name[1:]))                # three digits, so every page gets another name
    self.ok("/api/admin/convert", {})
    self.job()
    self.assertEqual({1: 0, 3: 1, 5: 2}, chapters(self.book))
    self.assertIn("0001.webp", names(self.book))

  def test_check_names(self):
    make_manga("Alpha", "Behind Chapters 1-3", 3, {1: "0", 2: "1", 3: "2"}, saved=True)
    make_manga("Alpha", "Alone", 2, {1: "0"}, saved=True)
    make_manga("Alpha", "Only Chapters 1-2", 2, {1: "0"}, saved=True)
    make_manga("Alpha", "Gap", 2, {1: "0", 2: "2"}, saved=True)
    make_manga("Alpha", "Early", 3, {1: "1", 2: "0", 3: "2"}, saved=True)
    self.assertEqual({
        "Behind Chapters 1-3": ("Behind Chapters 1-2", "2 chapters are marked, the name says 3."),
        "Only Chapters 1-2": (None, "The name says Chapters 1-2, but only the prologue is marked."),
        "Gap": (None, "Chapter 1 has no marker."), "Early": (None, "Chapter 1 starts before chapter 0."),
    }, {f["name"]: (f["new_name"], f["why"]) for f in self.ok("/api/admin/names")["found"]})


class PrologueTerminalTest(TerminalTest):
  def setUp(self):
    super().setUp()
    make_manga("Alpha", "Book Chapters 1-2", 6, {1: "0", 3: "1", 5: "2"}, saved=True)
    make_manga("Alpha", "New", 1)

  def test_marker(self):
    self.author("Alpha", "4", "1" + ENTER, "0" + ENTER, "2" + ENTER, "y", ESC, ESC)
    self.assertShown("Chapter 0 will start at page 2.")
    self.assertEqual({2: 0, 3: 1, 5: 2}, chapters(ALPHA / "Book Chapters 1-2"))

  def test_replace(self):
    self.author("Alpha", "3", "3", "1" + ENTER, "0" + ENTER, "1" + ENTER, "y", ENTER, ESC)
    self.assertShown("chapter 0: pages 0001-0002")
    self.assertEqual({1: 0, 2: 1, 4: 2}, chapters(ALPHA / "Book Chapters 1-2"))
