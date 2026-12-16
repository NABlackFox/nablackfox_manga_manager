"""The author menu: unzip, merge, edit merged chapters, chapter markers, delete pages."""
import shutil
import struct
import warnings
import zipfile
import zlib

from tests.support import (
    ENTER, ESC, LIBRARY, TRASH, TerminalTest, chapters, content, make_manga, make_zip, meta_of, names, picture, rename_fails_at,
    snapshot, trash_refuses,
)

ALPHA = LIBRARY / "Alpha"
BOOK = "Book Chapters 1-3"


class UnzipTest(TerminalTest):
  def test_unzip(self):
    make_zip(ALPHA, "nhentai-5 - x.zip", meta={"id": 5, "tags": []})
    make_zip(ALPHA, "two.zip", 3)
    make_zip(ALPHA, "bad.zip", extra="run.exe")
    make_zip(ALPHA, "done.zip")
    (ALPHA / "done").mkdir()
    self.author("Alpha", "1", "y", ENTER)
    self.assertShown("3 new", "1 already unzipped", "run.exe, which is not a page image", "Finished with 1 failure(s)")
    self.assertEqual(["bad.zip", "done", "done.zip", "nhentai-5 - x", "two"], names(ALPHA))
    self.assertEqual(["001.png", "002.png", "meta.json"], names(ALPHA / "nhentai-5 - x"))

  def test_refused_zips(self):
    make_zip(ALPHA, "wrong id nhentai.zip", meta={"nothing": 1})
    make_zip(ALPHA, "nhentai-7 - x.zip", meta={"id": 8})
    make_zip(ALPHA, "outside.zip", extra="../evil.png")
    make_zip(ALPHA, "empty.zip", pages=0)
    (ALPHA / "broken.zip").write_bytes(b"not a zip")
    before = snapshot()
    self.author("Alpha", "1", "y", ENTER)
    self.assertShown("meta.json holds no gallery information", "meta.json is for gallery 8", "points outside its own folder",
                     "the zip is empty", "File is not a zip file")
    self.assertEqual(before, snapshot())

  def test_broken_pictures(self):
    """They start like a picture, but the rest is missing or wrong."""
    good = picture("good")
    header = b"\x89PNG\r\n\x1a\n"

    def claims(side):
      """A tiny file that says it is side x side pixels."""
      size = b"IHDR" + struct.pack(">IIBBBBB", side, side, 8, 0, 0, 0, 0)
      return header + struct.pack(">I", 13) + size + struct.pack(">I", zlib.crc32(size)) + good[33:]

    for name, data in (("big.zip", claims(10_000)), ("cut.zip", picture("cut", "JPEG")[:-200]), ("garbage.zip", header + b"garbage" * 50),
                       ("huge.zip", claims(30_000))):
      ALPHA.mkdir(exist_ok=True)
      with zipfile.ZipFile(ALPHA / name, "w") as file:
        for page, content_of in (("001.png", good), ("002.png", data), ("003.png", good)):
          file.writestr(zipfile.ZipInfo(page), content_of)
    before = snapshot()
    with warnings.catch_warnings():
      warnings.simplefilter("ignore")                      # Pillow warns about the huge one by itself
      self.author("Alpha", "1", "y", ENTER)
    self.assertEqual(2, self.shown.count("(002.png is broken or incomplete)"))
    self.assertEqual(2, self.shown.count("(002.png has an absurd number of pixels)"))
    self.assertShown("Finished with 4 failure(s)")
    self.assertEqual(before, snapshot())

  def zip_of(self, name, *files, meta=None):
    """A zip with pictures under exactly these names."""
    ALPHA.mkdir(exist_ok=True)
    with zipfile.ZipFile(ALPHA / name, "w") as file:
      for inside in files:
        file.writestr(zipfile.ZipInfo(inside), picture(inside))
      if meta:
        file.writestr(zipfile.ZipInfo("meta.json"), meta)

  def test_names_that_trick_windows(self):
    self.zip_of("code.zip", "m/001.png", "m/\x1b[2Jhi.exe")
    self.zip_of("device.zip", "m/001.png", "m/CON.png")
    self.zip_of("dots.zip", "m/001.png", "m/.. /002.png")
    self.zip_of("drive.zip", "m/Q:/stolen/001.png")
    self.zip_of("hidden.zip", "m/001.png", "m/note.txt:002.png")
    self.zip_of("nested.zip", "001.png", meta='{"id": 5, "x": ' + "[" * 100_000 + "]" * 100_000 + "}")
    self.zip_of("twice.zip", "m/001.png", "m/001.PNG")
    before = snapshot()
    self.author("Alpha", "1", "y", ENTER)
    self.assertShown("Finished with 7 failure(s)", "it contains ?[2Jhi.exe", "it holds two files named m/001.PNG", "meta.json is not valid JSON")
    for name in ("m/CON.png", "m/.. /002.png", "m/Q:/stolen/001.png", "m/note.txt:002.png"):
      self.assertShown(name + " has a name that is not safe in Windows")
    self.assertNotIn("\x1b[2Jhi", self.shown)
    self.assertEqual(before, snapshot())

  def test_outer_folder_may_have_any_name(self):
    self.zip_of("good.zip", "What?/001.png", "What?/002.png")
    self.author("Alpha", "1", "y", ENTER)
    self.assertEqual(["001.png", "002.png"], names(ALPHA / "good"))

  def test_cancel_and_nothing(self):
    make_zip(ALPHA, "a.zip")
    before = snapshot()
    self.author("Alpha", "1", "n")
    self.author("Alpha", "1", ESC)
    self.assertEqual(before, snapshot())
    (ALPHA / "a.zip").unlink()
    self.author("Alpha", "1", ESC)
    self.assertShown("Nothing to unzip.")


class MergeTest(TerminalTest):
  def test_merge(self):
    make_manga("Alpha", "nhentai-11 - [Alpha] One [English]", 2, meta={"id": 11, "tags": [{"type": "tag", "name": "x"}]})
    make_manga("Alpha", "nhentai-12 - [Alpha] Two", 3)
    make_manga("Alpha", "Sub Chapters 1-2", 3, (1, 3))
    self.author("Alpha", "2", "9" + ENTER, "x" + ENTER, "3-1" + ENTER, ENTER, "1-2" + ENTER, "2 3" + ENTER, ENTER, "y", ENTER)
    self.assertShown("9 is out of range", '"x" is not a number', '"3-1" is not a valid range', "Pick at least one folder first",
                     "Already added, skipped: 2", "8 pages and 4 chapter(s)", "2 gallery ids")
    merged = ALPHA / "[Alpha] 11 One Chapters 1-4"
    self.assertEqual([merged.name], names(ALPHA))
    self.assertEqual({
        "0001.png": "nhentai-11 - [Alpha] One [English]/1", "0002.png": "nhentai-11 - [Alpha] One [English]/2",
        "0003.png": "nhentai-12 - [Alpha] Two/1", "0004.png": "nhentai-12 - [Alpha] Two/2", "0005.png": "nhentai-12 - [Alpha] Two/3",
        "0006.png": "Sub Chapters 1-2/1", "0007.png": "Sub Chapters 1-2/2", "0008.png": "Sub Chapters 1-2/3",
    }, content(merged))
    self.assertEqual(([11, 12], {1: 1, 3: 2, 6: 3, 8: 4}), (meta_of(merged)["ids"], chapters(merged)))
    self.assertEqual(3, len(names(TRASH)))

  def test_order_and_merged_name(self):
    make_manga("Alpha", "Aa", 1)
    make_manga("Alpha", "Bb Chapters 1-2", 2, (1, 2))
    self.author("Alpha", "2", "2" + ENTER, "1" + ENTER, ENTER, "y", ENTER)
    self.assertEqual(["Bb Chapters 1-3"], names(ALPHA))
    self.assertEqual("Aa/1", content(ALPHA / "Bb Chapters 1-3")["0003.png"])
    self.assertEqual({1: 1, 2: 2, 3: 3}, chapters(ALPHA / "Bb Chapters 1-3"))

  def test_nothing_changes(self):
    make_manga("Alpha", "One", 1)
    self.author("Alpha", "2", ENTER)
    self.assertShown("At least two manga folders are required")
    make_manga("Alpha", "Two", 1)
    (ALPHA / "Empty 1").mkdir()
    (ALPHA / "Empty 2").mkdir()
    before = snapshot()
    self.author("Alpha", "2", ESC)
    self.author("Alpha", "2", "3 4" + ENTER, ENTER, "n", "3 4" + ENTER, ENTER, ESC, ESC)
    self.author("Alpha", "2", "1" + ENTER, ENTER, ENTER, ESC)
    self.assertShown("Select at least two manga")
    self.author("Alpha", "2", "1 2" + ENTER, ENTER, ENTER, ESC)
    self.assertShown("No image files found")
    self.assertEqual(before, snapshot())
    make_manga("Alpha", "One Chapters 1-2", 1)
    before = snapshot()
    self.author("Alpha", "2", "3 5" + ENTER, ENTER, ENTER, ESC)
    self.assertShown('"One Chapters 1-2" already exists')
    self.assertEqual(before, snapshot())

  def test_recycle_bin_refuses(self):
    make_manga("Alpha", "One", 1)
    make_manga("Alpha", "Two", 1)
    trash_refuses.add("Two")
    self.author("Alpha", "2", "1 2" + ENTER, ENTER, "y", ENTER)
    self.assertShown("Two (the recycle bin is full)")
    self.assertEqual(["One Chapters 1-2", "Two"], names(ALPHA))


class EditMergedTest(TerminalTest):
  def setUp(self):
    super().setUp()
    self.book = make_manga("Alpha", BOOK, 6, (1, 3, 5), meta={"id": 1, "ids": [1, 2, 3]})
    make_manga("Alpha", "New", 3, meta={"id": 9})

  def test_add(self):
    make_manga("Alpha", "Other Chapters 1-2", 2, (1, 2))
    (ALPHA / "Zero").mkdir()
    self.author("Alpha", "3", "1", "1" + ENTER, "1 2 3" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("Already merged folders", "no images, adds no chapter", "Chapters 5-6", "6 pages -> 11 pages", "4 gallery ids")
    book = ALPHA / "Book Chapters 1-6"
    self.assertEqual([book.name], names(ALPHA))
    pages = content(book)
    self.assertEqual(["New/1", "Other Chapters 1-2/1", "Other Chapters 1-2/2"],
                     [pages[n] for n in ("0007.png", "0010.png", "0011.png")])
    self.assertEqual(([1, 2, 3, 9], {1: 1, 3: 2, 5: 3, 7: 4, 10: 5, 11: 6}), (meta_of(book)["ids"], chapters(book)))

  def test_add_with_a_broken_character(self):
    """Half an emoji cannot be saved. That may not stop the change after the pages were put in."""
    (ALPHA / "New" / "meta.json").write_text('{"id": 9, "tags": [{"type": "tag", "name": "half \\ud83d"}]}', encoding="utf-8")
    (ALPHA / BOOK / "meta.json").write_text('{"ids": [1, 2, 3], "title": "half \\ud83d"}', encoding="utf-8")
    self.author("Alpha", "3", "1", "1" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    book = ALPHA / "Book Chapters 1-4"
    self.assertEqual([book.name], names(ALPHA))
    self.assertEqual(([1, 2, 3, 9], "half ?"), (meta_of(book)["ids"], meta_of(book)["title"]))

  def test_insert(self):
    self.author("Alpha", "3", "2", "1" + ENTER, "x" + ENTER, "5" + ENTER, "2" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("Enter a chapter from 1 to 4.", "become 3-4", "pages 0003-0006 become 0006-0009", "3 pages inserted as chapter 2.")
    self.assertEqual({
        "0001.png": BOOK + "/1", "0002.png": BOOK + "/2", "0003.png": "New/1", "0004.png": "New/2", "0005.png": "New/3",
        "0006.png": BOOK + "/3", "0007.png": BOOK + "/4", "0008.png": BOOK + "/5", "0009.png": BOOK + "/6",
    }, content(ALPHA / "Book Chapters 1-4"))
    self.assertEqual({1: 1, 3: 2, 6: 3, 8: 4}, chapters(ALPHA / "Book Chapters 1-4"))

  def test_insert_two_at_the_end(self):
    make_manga("Alpha", "Newer", 1)
    self.author("Alpha", "3", "2", "1" + ENTER, "4" + ENTER, "1 2" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("No pages after it, nothing to shift.", "inserted as chapters 4-5")
    self.assertEqual({1: 1, 3: 2, 5: 3, 7: 4, 10: 5}, chapters(ALPHA / "Book Chapters 1-5"))

  def test_update(self):
    self.author("Alpha", "3", "3", "1" + ENTER, "4" + ENTER, "2" + ENTER, "1 1" + ENTER, "1" + ENTER, "y", ENTER, ESC)
    self.assertShown("Enter a chapter from 1 to 3.", "Enter exactly one number.", "chapter 2: pages 0003-0004", "pages 0005-0006 become 0006-0007",
                     "Chapter 2 replaced: 2 pages -> 3 pages.")
    pages = content(self.book)
    self.assertEqual(("New/1", BOOK + "/5"), (pages["0003.png"], pages["0006.png"]))
    self.assertEqual({1: 1, 3: 2, 6: 3}, chapters(self.book))
    self.assertEqual([".replaced_pages_3-4", "New"], names(TRASH))

  def test_update_same_length_and_empty(self):
    shutil.rmtree(ALPHA / "New")
    make_manga("Alpha", "New", 2)
    (ALPHA / "Nothing").mkdir()
    self.author("Alpha", "3", "3", "1" + ENTER, "1" + ENTER, "2" + ENTER, ENTER, ESC, ESC, ESC, ESC)
    self.assertShown("No image files found in Nothing.")
    self.author("Alpha", "3", "3", "1" + ENTER, "1" + ENTER, "1" + ENTER, "y", ENTER, ESC)
    self.assertShown("Same length, nothing to shift.")

  def test_cancel_everywhere(self):
    before = snapshot()
    one = "1" + ENTER
    for keys in (("1", ESC), ("1", one, one, ENTER, "n", ESC, ESC),          # one Esc for every question
                 ("2", ESC), ("2", one, one, one, ENTER, ESC, ESC, ESC, ESC),
                 ("3", ESC), ("3", one, one, one, "n", ESC, ESC, ESC)):
      self.author("Alpha", "3", *keys, ESC)
    self.assertEqual(before, snapshot())

  def test_back_and_another_answer(self):
    make_manga("Alpha", "Other Chapters 1-2", 2, (1, 2))
    (ALPHA / "Zero").mkdir()
    self.author("Alpha", "3", "2", "2" + ENTER, "1" + ENTER, "1" + ENTER, ENTER, "n", ESC, ESC,        # back to the merged manga
                "1" + ENTER, "2" + ENTER, "2" + ENTER, ENTER, ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("No image files", "3 pages inserted as chapter 2.")
    self.assertEqual(["Book Chapters 1-4", "Other Chapters 1-2", "Zero"], names(ALPHA))

  def test_undo(self):
    before = snapshot()
    for keys, target in ((("1", "1" + ENTER, "1" + ENTER, ENTER, "y"), "0008.png"),
                         (("2", "1" + ENTER, "2" + ENTER, "1" + ENTER, ENTER, "y"), "0008.png"),
                         (("3", "1" + ENTER, "2" + ENTER, "1" + ENTER, "y"), "0004.png")):
      with rename_fails_at(target):
        self.author("Alpha", "3", *keys, ENTER, ESC)
      self.assertShown("Failed: the file is in use", "Everything was rolled back. Nothing was changed.")
      self.assertEqual(before, snapshot(), target)

  def test_leftover_folder(self):
    (self.book / ".splice_staging").mkdir()
    self.author("Alpha", "3", "1", "1" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("Leftover folder from an earlier run")

  def test_missing_marker(self):
    (self.book / "0003-chapter2.png").rename(self.book / "0003.png")
    self.author("Alpha", "3", "2", "1" + ENTER, "2" + ENTER, "4" + ENTER, ESC, ESC, ESC, ESC)
    self.assertShown("Chapter 2 has no marker", "no marker")
    self.author("Alpha", "3", "3", "1" + ENTER, "1" + ENTER, ESC, ESC, ESC)
    self.assertShown("Chapter 2 has no marker")

  def test_needs_folders(self):
    shutil.rmtree(ALPHA / "New")
    self.author("Alpha", "3", "1", ENTER, "2", ENTER, "3", ENTER, ESC)
    self.assertShown("You need a merged folder")

  def test_folder_cannot_be_renamed(self):
    with rename_fails_at("Book Chapters 1-4"):
      self.author("Alpha", "3", "1", "1" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("Could not rename the merged folder (the file is in use)")
    self.assertEqual(9, len(content(self.book)))
    make_manga("Alpha", "New", 1)
    (ALPHA / "Book Chapters 1-5").mkdir()
    self.author("Alpha", "3", "1", "1" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("The folder will not be renamed")

  def test_thousand_pages(self):
    big = make_manga("Alpha", "Big Chapters 1-1", 999, (1,), width=3)
    self.author("Alpha", "3", "1", "1" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("Page names get 4 digits, so every page is renamed.")
    self.assertFalse(big.exists())
    pages = content(ALPHA / "Big Chapters 1-2")
    self.assertEqual(("Big Chapters 1-1/1", "New/1"), (pages["0001.png"], pages["1000.png"]))

  def test_ten_thousand_pages(self):
    big = make_manga("Alpha", "Big Chapters 1-1", 1, (1,))
    (big / "9999.png").write_bytes(picture("last"))                # only the number counts
    self.author("Alpha", "3", "1", "1" + ENTER, "1" + ENTER, ENTER, "y", ENTER, ESC)
    self.assertShown("Page names get 5 digits, so every page is renamed.")
    pages = content(ALPHA / "Big Chapters 1-2")
    self.assertEqual(("Big Chapters 1-1/1", "last", "New/1"), (pages["00001.png"], pages["09999.png"], pages["10000.png"]))


class MarkerTest(TerminalTest):
  def test_move_and_set(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3, 5))
    self.author("Alpha", "4", "1" + ENTER, "9" + ENTER, "2" + ENTER, "x" + ENTER, "99" + ENTER, "5" + ENTER, "1" + ENTER, "4" + ENTER, "y",
                "2" + ENTER, "4" + ENTER, ENTER, "3" + ENTER, "n", ESC, "2" + ENTER, ESC, ESC, ESC)
    self.assertShown("Enter a chapter from 1 to 3.", "Enter a page number.", "Page 99 does not exist", "must start before it", "must start after it",
                     "Chapter 2 already starts at page 4")
    self.assertShown("Chapter 2: page 3 → page 4", "3 file names will lose the old -chapter ending")
    self.assertEqual({1: 1, 4: 2, 5: 3}, chapters(book))

  def test_first_marker(self):
    plain = make_manga("Alpha", "Plain", 2)
    self.author("Alpha", "4", "1" + ENTER, "1" + ENTER, "1" + ENTER, "y", ESC, ESC)
    self.assertEqual((["0001.png", "0002.png", "meta.json"], {1: 1}), (names(plain), chapters(plain)))

  def test_undo_and_nothing(self):
    (ALPHA / "Empty").mkdir(parents=True)
    self.author("Alpha", "4", ENTER)
    self.assertShown("No folder with numbered pages")
    make_manga("Alpha", BOOK, 6, (1, 3, 5))
    before = snapshot()
    with rename_fails_at("0003.png"):
      self.author("Alpha", "4", "1" + ENTER, "2" + ENTER, "4" + ENTER, "y", ENTER, ESC, ESC)
    self.assertShown("Failed: the file is in use", "Everything was rolled back.")
    self.assertEqual(before, snapshot())
    self.author("Alpha", "4", ESC)


class DeletePagesTest(TerminalTest):
  def test_delete(self):
    book = make_manga("Alpha", BOOK, 6, (1, 3, 5))
    self.author("Alpha", "5", "1" + ENTER, "3" + ENTER, "5-6 3" + ENTER, ENTER, "y", "y", "y", ENTER)
    self.assertShown("[chapter 2 marker]", "Already added, skipped: 3", "WARNING 3/3", "Removed 3 image file(s)", "3 numbered page image(s) remain")
    self.assertEqual({"0001.png": BOOK + "/1", "0002.png": BOOK + "/2", "0003.png": BOOK + "/4"}, content(book))
    self.assertEqual({1: 1, 3: 2}, chapters(book))
    self.assertEqual([".delete_pages_staging"], names(TRASH))

  def test_cancel(self):
    make_manga("Alpha", "Plain", 3)
    before = snapshot()
    for keys in ((ESC,), ("1" + ENTER, ESC, ESC), ("1" + ENTER, "1" + ENTER, ENTER, "n", ESC, ESC),
                 ("1" + ENTER, "1" + ENTER, ENTER, "y", "n", ESC, ESC), ("1" + ENTER, "1" + ENTER, ENTER, "y", "y", ESC, ESC, ESC)):
      self.author("Alpha", "5", *keys)
    self.assertEqual(before, snapshot())

  def test_undo_and_problems(self):
    plain = make_manga("Alpha", "Plain", 4)
    pick = ("5", "1" + ENTER, "1" + ENTER, ENTER, "y", "y", "y", ENTER)
    before = snapshot()
    with rename_fails_at("0002.png"):
      self.author("Alpha", *pick)
    self.assertShown("Deletion/renumbering failed: the file is in use")
    self.assertEqual(before, snapshot())
    (plain / "0002.jpg").write_bytes(b"x")
    self.author("Alpha", *pick)
    self.assertShown("appear more than once with different extensions: 2")
    (plain / "0002.jpg").unlink()
    trash_refuses.add(".delete_pages_staging")
    self.author("Alpha", *pick)
    self.assertShown("could not be sent to the recycle bin", "still in the hidden folder")
    self.author("Alpha", *pick)
    self.assertShown("already exists. Check it before running this again.")

  def test_no_pages(self):
    (ALPHA / "Empty").mkdir(parents=True)
    self.author("Alpha", "5", ENTER)
    self.assertShown("No folders with numbered page images were found.")
