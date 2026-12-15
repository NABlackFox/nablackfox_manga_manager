"""Admin menu: functions for the whole library."""
from terminal.admin_menu.check_names import check_names
from terminal.admin_menu.convert import convert_to_webp
from terminal.admin_menu.grab_by_hand import grab_by_hand
from terminal.admin_menu.grab_zips import grab_zips
from terminal.admin_menu.switch_markers import switch_markers
from terminal.shared.menu import MenuItem, run_menu
from terminal.shared.ui import BOLD, RESET, Screen

# Every function is called with (library)
ITEMS = [
    MenuItem("Grab zip file", grab_zips),
    MenuItem("Grab zip file (manual mode)", grab_by_hand),
    MenuItem("Convert images to WebP and fix page names", convert_to_webp),
    MenuItem("Check chapter names", check_names),
    MenuItem("Move old chapter markers into meta.json (one time)", switch_markers),
]


def run_admin_menu(library):
  def show_top():
    Screen(library).open()
    print(f"  {BOLD}Admin menu{RESET}\n")

  run_menu(ITEMS, show_top, "Esc to return, Ctrl+C to exit.", library)
