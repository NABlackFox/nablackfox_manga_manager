"""Keeps the one rule of the project: core does the work, terminal and web only show it."""
import ast
import re
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent


def python_files(folder):
  return sorted((PROJECT / folder).rglob("*.py"))


def imported_by(tree):
  for node in ast.walk(tree):
    if isinstance(node, ast.Import):
      yield from (name.name for name in node.names)
    elif isinstance(node, ast.ImportFrom):
      yield node.module or ""


class StructureTest(unittest.TestCase):
  def test_core_does_not_know_the_screens(self):
    self.assertTrue(python_files("core"))
    for file in python_files("core"):
      tree = ast.parse(file.read_text(encoding="utf-8"))
      for module in imported_by(tree):
        self.assertNotIn(module.split(".")[0], ("terminal", "web", "main", "prompt_toolkit"), f"{file.name} imports {module}")
      for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
          self.assertNotIn(node.func.id, ("print", "input"), f"{file.name}, line {node.lineno}")

  def test_web_does_not_use_the_terminal(self):
    for file in python_files("web"):
      for module in imported_by(ast.parse(file.read_text(encoding="utf-8"))):
        self.assertNotEqual("terminal", module.split(".")[0], f"{file.name} imports {module}")

  def test_terminal_asks_with_prompts(self):
    for file in python_files("terminal"):
      for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
          self.assertNotEqual("input", node.func.id, f"{file.name}, line {node.lineno}: use terminal/shared/prompts.py, it knows Esc")

  def test_web_uses_its_own_popup(self):
    scripts = sorted((PROJECT / "web").rglob("*.js"))
    self.assertTrue(scripts)
    for file in scripts:
      for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), start=1):
        self.assertIsNone(re.search(r"\b(alert|confirm|prompt)\(", line), f"{file.name}, line {number}: use MM.ask or MM.tell (dialog.js)")


if __name__ == "__main__":
  unittest.main()
