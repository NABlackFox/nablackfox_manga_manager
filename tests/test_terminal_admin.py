"""The admin menu: grab zips, grab by hand, new author folders, convert to WebP."""
import json
import shutil

from tests.support import (
    DOWNLOADS, ENTER, ESC, LIBRARY, PROGRAM, TerminalTest, content, make_manga, make_zip, names, picture, rename_fails_at, snapshot,
)

AB, B = "nhentai-1 - [A Circle (Bee)] x.zip", "nhentai-2 - [Bee] y.zip"
CODE_1, CODE_2 = "nhentai-11.zip", "nhentai-12.zip"


class GrabTest(TerminalTest):
  def setUp(self):
    super().setUp()
    (LIBRARY / "Alpha").mkdir()

  def grab(self, zips, *keys):
    for name in zips:
      make_zip(DOWNLOADS, name)
    return self.admin("1", *keys, ENTER)

  def inside(self, author):
    return names(LIBRARY / author)

  def test_matching(self):
    (LIBRARY / "Gamma").mkdir()
    make_zip(DOWNLOADS, "other.zip")
    make_zip(DOWNLOADS, "nhentai-9 - [Alpha] bad.zip", extra="run.exe")
    make_zip(LIBRARY / "Alpha", "nhentai-8 - [Alpha] again.zip")
    (LIBRARY / "Alpha" / "nhentai-7 - [Alpha] folder").mkdir()
    self.grab(["nhentai-5 - [alpha!] a.zip", "nhentai-6 - (C94) [Some Circle (Gamma Ray)] b.zip", "nhentai-8 - [Alpha] again.zip",
               "nhentai-7 - [Alpha] folder.zip"], "y")
    self.assertShown("Matched ZIP files: 4", "destination file already exists", "Moved: 4", "Not unzipped yet.")
    self.assertEqual(["nhentai-6 - (C94) [Some Circle (Gamma Ray)] b.zip"], self.inside("Gamma"))
    self.assertEqual(["nhentai-5 - [alpha!] a.zip", "nhentai-7 - [Alpha] folder", "nhentai-7 - [Alpha] folder.zip", "nhentai-8 - [Alpha] again.zip",
                      "nhentai-9 - [Alpha] bad.zip"], self.inside("Alpha"))
    self.assertEqual(["nhentai-8 - [Alpha] again.zip", "other.zip"], names(DOWNLOADS))

  def test_cancel(self):
    for name in ("nhentai-5 - [Alpha] a.zip", CODE_1):
      make_zip(DOWNLOADS, name)
    before = snapshot()
    for key in ("n", ESC):
      self.admin("1", key)             # straight back to the admin menu
      self.assertEqual((before, 2), (snapshot(), len(names(DOWNLOADS))))

  def test_esc_goes_one_step_back(self):
    for name in (AB, CODE_1):
      make_zip(DOWNLOADS, name)
    before = snapshot()
    self.grab([], "y", "3", ESC, ESC, "n", "y", ESC, "n")
    self.assertShown("Choose the folder name:", "These file names do not say who the author is.", "Skipped.")
    self.assertEqual((before, 2), (snapshot(), len(names(DOWNLOADS))))
    self.grab([], "y", ESC, ESC)       # Esc at "Create a folder": the second zip is not asked any more
    self.assertShown("Author folders created: 0", "still in download folder: 2")
    self.assertNotIn("Skipped.", self.shown)
    self.assertEqual(before, snapshot())

  def test_nothing_there(self):
    self.grab([])
    self.assertShown("No matching ZIP files were found.")
    shutil.rmtree(DOWNLOADS)
    self.grab([])
    self.assertShown("Download folder does not exist")

  def test_new_folder_is_matched_again(self):
    self.grab([AB, B], "y", "2")
    self.assertEqual([AB, B], self.inside("Bee"))
    self.assertShown("Found 2 possible new author(s).", "Not moved, still in download folder: 0", "Not unzipped yet.")

  def test_custom_names(self):
    self.grab([AB, B], "y", "93", "a/b" + ENTER, "con" + ENTER, ENTER, ESC, "3", "My Name" + ENTER, "n")      # 9 does nothing
    self.assertShown("cannot be empty", '"a/b" cannot be used', '"con" cannot be used')
    self.assertEqual([AB], self.inside("My Name"))
    self.assertEqual([B], names(DOWNLOADS))

  def test_zips_with_only_the_code(self):
    self.grab([CODE_1, CODE_2], "y", "Foo" + ENTER, "y", "foo" + ENTER, "y")
    self.assertShown("Use the existing folder Foo?")
    self.assertEqual([CODE_1, CODE_2], self.inside("Foo"))
    self.assertEqual(1, self.shown.count("Not unzipped yet."))

  def test_existing_folder_refused_and_stop(self):
    self.grab([CODE_1, CODE_2], "y", "alpha" + ENTER, "n", ESC, "n", ESC)
    self.assertShown("Skipped.", "Moved: 0")
    self.assertNotIn("Not unzipped yet.", self.shown)
    self.assertEqual([CODE_1, CODE_2], names(DOWNLOADS))

  def test_fully_japanese_names(self):
    zips = ["nhentai-6 - [山田太郎] a.zip", "nhentai-7 - [鈴木] b.zip"]
    self.grab(zips, "y", "1", "y", "1")
    self.assertEqual(([zips[0]], [zips[1]]), (self.inside("山田太郎"), self.inside("鈴木")))

  def test_zip_in_the_way(self):
    make_zip(LIBRARY / "Alpha", CODE_1)
    self.grab([CODE_1], "y", "Alpha" + ENTER, "y")
    self.assertShown("[FAILED]", "already exists", "still in download folder: 1")


class GrabByHandTest(TerminalTest):
  def test_by_hand(self):
    (LIBRARY / "Alpha").mkdir()
    for name in (CODE_1, CODE_2, AB):
      make_zip(DOWNLOADS, name)
    make_zip(LIBRARY / "Alpha", CODE_2)
    self.admin("2", "2-3" + ENTER, ENTER, ESC, "2-3" + ENTER, ENTER, "nobody" + ENTER, "ALPHA" + ENTER, "n",
               "alpha" + ENTER, "y", ENTER, ESC)
    self.assertShown("ZIPs to move", 'No author folder named "nobody"', "already exists, will be skipped",
                     "Moved: 1", "Failed: 1", "Not unzipped yet.")
    self.assertEqual([AB, CODE_2], names(DOWNLOADS))
    self.assertEqual([CODE_1, CODE_2], names(LIBRARY / "Alpha"))

  def test_last_zip_and_no_folder(self):
    (LIBRARY / "Alpha").mkdir()
    make_zip(DOWNLOADS, CODE_1)
    self.admin("2", "1" + ENTER, ENTER, "Alpha" + ENTER, "y", ENTER, ENTER)
    self.assertShown("No nhentai ZIP files left")
    shutil.rmtree(DOWNLOADS)
    self.admin("2", ENTER)
    self.assertShown("Download folder does not exist")


class ConvertTest(TerminalTest):
  def convert(self):
    return self.admin("3", "y", ENTER)

  def test_asks_first(self):
    make_manga("Alpha", "Book", 2, width=1)
    before = snapshot()
    for key in ("n", ESC):
      self.admin("3", key)
      self.assertShown("The originals are deleted", "Continue? (y/n)")
      self.assertNotIn("Scanning", self.shown)
      self.assertEqual(before, snapshot())
    self.assertFalse((PROGRAM / "webp_converted.json").exists())

  def test_convert(self):
    book = make_manga("Alpha", "Book Chapters 1-2", 3, (1, 3))
    odd = LIBRARY / "Beta" / "Odd"
    odd.mkdir(parents=True)
    for name in ("page_2.jpg", "page_10.jpg", "page_1.jpg"):
      (odd / name).write_bytes(picture(name, "JPEG"))
    clash = make_manga("Beta", "Clash", 2)
    (clash / "0001.webp").write_bytes(picture("clash", "WEBP"))
    broken = make_manga("Beta", "Broken", 1)
    (broken / "0002.png").write_bytes(b"no picture")
    (broken / "0003.__webp_tmp__.webp").write_bytes(b"left over")
    (LIBRARY / "Alpha" / "face.png").write_bytes(picture("face"))
    make_manga("Beta", "Ready", 2, ext=".webp")
    self.convert()
    self.assertShown("Found 2 author folder(s), 5 chapter folder(s).", "[AUTHOR IMAGE] Alpha: 1 converted", "0001.webp already exists",
                     "(nothing to change)", "Images renamed:          ")
    self.assertEqual(["0001-chapter1.webp", "0002.webp", "0003-chapter2.webp"], names(book))
    self.assertEqual(["0001.webp", "0002.webp", "0003.webp"], names(odd))
    self.assertEqual(["0001.webp", "0002.png"], names(broken))
    self.assertIn("face.webp", names(LIBRARY / "Alpha"))
    remembered = json.loads((PROGRAM / "webp_converted.json").read_text(encoding="utf-8"))
    self.assertEqual((3, str(LIBRARY), ["Alpha/Book Chapters 1-2", "Beta/Odd", "Beta/Ready"]),
                     (remembered["version"], remembered["root"], sorted(remembered["folders"])))

    shutil.rmtree(odd)
    self.convert()
    self.assertShown("[MARKER REMOVED] Beta/Odd", "(already converted)", "Folders already marked:  2")

  def test_same_name_twice(self):
    book = make_manga("Alpha", "Book", 2)
    (book / "0001.jpg").write_bytes(picture("other", "JPEG"))
    for name in ("0002.__webp_tmp__.webp", "0002.png.__webp_tmp__"):       # left over from a crash
      (book / name).write_bytes(b"left over")
    self.convert()
    self.assertShown("0001.png: 0001.webp already exists", "2 converted, 0 renamed, 1 skipped")
    self.assertEqual(["0001.png", "0001.webp", "0002.webp"], names(book))

  def test_same_name_twice_keeps_its_number(self):
    book = make_manga("Alpha", "Book", 2, width=3)
    (book / "001.webp").write_bytes(picture("other", "WEBP"))
    self.convert()
    self.assertShown("001.png: 001.webp already exists")
    self.assertEqual(["0001.png", "0001.webp", "0002.webp"], names(book))

  def test_finished_by_an_older_version(self):
    """Folders that were finished when pages had three digits are checked once more."""
    book = make_manga("Alpha", "Book", 2, ext=".webp", width=3)
    remembered = {"version": 2, "root": str(LIBRARY), "folders": {"Alpha/Book": {"mtime": book.stat().st_mtime_ns}}}
    (PROGRAM / "webp_converted.json").write_text(json.dumps(remembered), encoding="utf-8")
    self.convert()
    self.assertEqual({"0001.webp": "Book/1", "0002.webp": "Book/2"}, content(book))
    self.convert()
    self.assertShown("(already converted)")

  def test_rename_is_undone(self):
    book = make_manga("Alpha", "Book", 3, ext=".webp", width=1)
    with rename_fails_at("0002.webp"):
      self.convert()
    self.assertShown("could not rename pages (the file is in use). Nothing was renamed.")
    self.assertEqual({f"{n}.webp": f"Book/{n}" for n in (1, 2, 3)}, content(book))
    self.convert()
    self.assertEqual({f"000{n}.webp": f"Book/{n}" for n in (1, 2, 3)}, content(book))

  def test_empty_library(self):
    (LIBRARY / "Alpha").mkdir()
    self.admin("3", "y", ESC)
    self.assertShown("Found 1 author folder(s), 0 chapter folder(s).")
    self.assertEqual(["Alpha"], list({path.split("/")[1] for path in snapshot()}))


class CheckNamesTest(TerminalTest):
  def test_all_right(self):
    make_manga("Alpha", "Book Chapters 1-2", 2, (1, 2))
    self.admin("4", ENTER)
    self.assertShown("Every folder name fits its chapters.")

  def test_asks_twice(self):
    make_manga("Alpha", "Added", 2, (1, 2))
    make_manga("Alpha", "Ahead Chapters 1-5", 2, (1, 2))
    make_manga("Alpha", "Unmarked Chapters 1-2", 2)
    before = snapshot()
    self.admin("4", "n", ESC, ENTER)
    self.assertEqual(before, snapshot())
    self.assertShown("Look at these yourself", "no chapter is marked", "Nothing was renamed.")
    self.admin("4", "y", "n", ENTER)
    self.assertShown("Renamed 1 folder.")
    self.assertEqual(["Added Chapters 1-2", "Ahead Chapters 1-5", "Unmarked Chapters 1-2"], names(LIBRARY / "Alpha"))
    self.admin("4", "y", ENTER)
    self.assertEqual(["Added Chapters 1-2", "Ahead Chapters 1-2", "Unmarked Chapters 1-2"], names(LIBRARY / "Alpha"))

  def test_rename_fails(self):
    make_manga("Alpha", "One", 2, (1, 2))
    make_manga("Alpha", "Two", 2, (1, 2))
    with rename_fails_at("One Chapters 1-2"):
      self.admin("4", "y", ENTER)
    self.assertShown("Renamed 1 folder.", "One could not be renamed: the file is in use")
    self.assertEqual(["One", "Two Chapters 1-2"], names(LIBRARY / "Alpha"))
