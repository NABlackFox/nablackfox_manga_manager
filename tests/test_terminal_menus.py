"""Starting the program, choosing an author, and moving between the menus."""
import webbrowser
from unittest import mock

from tests.support import CTRL_R, ENTER, ESC, LIBRARY, TerminalTest, main, make_manga, make_zip
from terminal.shared.prompts import ask_steps


class StartTest(TerminalTest):
  def start(self, *arguments):
    def run():
      with mock.patch("sys.argv", ["main.py", *arguments]):
        main.main()
    return run

  def test_start_menu(self):
    make_manga("Alpha", "Book", 1)
    self.type("x2", ESC, ESC, start=self.start())          # x does nothing, 2 = manager, Esc, Esc
    self.assertShown("What do you want to do?", "Authors", "Goodbye!")

  def test_arguments(self):
    make_manga("Alpha", "Book", 1)
    for word in ("manage", "-m", "--manager"):
      self.type(ESC, start=self.start(word))
      self.assertShown("Authors", "Goodbye!")
    for arguments, code, text in ((("-h",), 0, "Usage:"), (("download",), 0, "a page in the browser now"),
                                  (("what",), 2, "Unknown argument: what"), (("read", "now"), 2, "Unknown argument: read now")):
      with self.assertRaises(SystemExit) as stop:
        self.type(start=self.start(*arguments))
      self.assertEqual(code, stop.exception.code, text)

  def test_browser_mode(self):
    make_manga("Alpha", "Book", 1)
    with mock.patch.object(webbrowser, "open", return_value=True) as opened:
      for word in ("web", "read"):                         # read: the old name
        self.type(ENTER, start=self.start(word))
        self.assertShown("Browser", "http://127.0.0.1:")
        self.type(word + ENTER, ESC, ESC)                  # Esc stops it too
    self.assertEqual(4, opened.call_count)
    with mock.patch.object(webbrowser, "open", return_value=False):
      self.type("1", ENTER, ESC, start=self.start())
      self.assertShown("Could not open the browser automatically")


class StepsTest(TerminalTest):
  def steps(self, *answers):
    """Three questions that are answered with `answers`. Returns the result and which questions were asked."""
    answers, asked = list(answers), []

    def step(*before):
      asked.append(before)
      return answers.pop(0)
    return ask_steps(step, step, step), asked

  def test_one_step_back(self):
    self.assertEqual(([1, 2, 3], [(), (1,), (1, 2)]), self.steps(1, 2, 3))
    self.assertEqual((None, [()]), self.steps(None))
    self.assertEqual((None, [(), (1,), (1, 2), (1,), ()]), self.steps(1, 2, None, None, None))
    self.assertEqual(([1, 5, 6], [(), (1,), (1, 2), (1,), (1, 5)]), self.steps(1, 2, None, 5, 6))


class ManagerTest(TerminalTest):
  def test_author_list(self):
    for name in ("Alpha", "beta", "9 Lives", "Écu"):
      make_manga(name, "Book", 1)
    (LIBRARY / ".hidden").mkdir()
    self.type("nobody" + ENTER, ENTER, '"ALPHA"' + ENTER, ESC, ESC)
    self.assertShown("Authors", 'No author folder named "nobody"', "Author:", "Book/")
    self.assertNotIn(".hidden", self.shown)

  def test_many_authors(self):
    for number in range(12):
      (LIBRARY / f"Author {number}").mkdir()
    (LIBRARY / ("An author with a name that is much too long for the screen " * 2).strip()).mkdir()
    self.type(ESC)
    self.assertShown("...", "(0)")
    (LIBRARY / ("An author with a name that is much too long for the screen " * 2).strip()).rmdir()
    self.type(ESC)
    row = next(line for line in self.shown.splitlines() if "Author 0" in line)
    self.assertLess(row.index("Author 0"), row.index("Author 1"))

  def test_author_menu(self):
    make_manga("Alpha", "Book", 1)
    make_zip(LIBRARY / "Alpha", "b.zip")
    (LIBRARY / "Alpha" / "note.txt").write_text("x")
    self.author("Alpha", CTRL_R, "3", ESC)
    self.assertShown("1 folders, 1 zips", "b.zip", "note.txt", "Refreshed.", "Unzip manga", "Delete pages", "Update Chapter", "Re-arrange Chapters")

  def test_admin_menu(self):
    make_manga("Alpha", "Book", 1)
    self.admin()
    self.assertShown("Admin menu", "Grab zip file (manual mode)", "Convert images to WebP")

  def test_empty_library(self):
    self.type()
    self.assertShown("No author folders found")
