"""Author menu > Edit Merged Chapters: replace a chapter, or put the chapters in another order."""
from terminal.author_menu.edit_merged.rearrange import run_rearrange
from terminal.author_menu.edit_merged.replace import run_update_chapter
from terminal.shared.menu import MenuItem, run_menu
from terminal.shared.ui import Screen

# Every function is called with (author, library)
ITEMS = [
    MenuItem("Update Chapter", run_update_chapter, "replace a chapter with a longer or shorter version"),
    MenuItem("Re-arrange Chapters", run_rearrange, "put the chapters in another order"),
]


def run_edit_merged_menu(author, library):
  run_menu(ITEMS, Screen(library, "Edit Merged Chapters", author).open, "Esc to go back.", author, library)
