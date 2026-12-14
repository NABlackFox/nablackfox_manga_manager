"""Author menu > Edit Merged Chapters: add, insert or replace chapters of a merged manga."""
from terminal.author_menu.edit_merged.add import run_add_new_chapters
from terminal.author_menu.edit_merged.insert import run_add_missing_chapter
from terminal.author_menu.edit_merged.replace import run_update_chapter
from terminal.shared.menu import MenuItem, run_menu
from terminal.shared.ui import Screen

# Every function is called with (author, library)
ITEMS = [
    MenuItem("Add New Chapters", run_add_new_chapters, "put new chapters after the last page"),
    MenuItem("Add Missing Chapter", run_add_missing_chapter, "insert a chapter in the middle, the rest shifts"),
    MenuItem("Update Chapter", run_update_chapter, "replace a chapter with a longer or shorter version"),
]


def run_edit_merged_menu(author, library):
  run_menu(ITEMS, Screen(library, "Edit Merged Chapters", author).open, "Esc to go back.", author, library)
