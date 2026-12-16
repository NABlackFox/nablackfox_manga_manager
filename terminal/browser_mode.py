"""Browser: start the web side, open the browser, and stop it again on Enter or Esc."""
import webbrowser

from terminal.shared.prompts import pause
from terminal.shared.ui import BOLD, DIM, RED, RESET, Screen
from web.server import start_server


def run_browser_mode(library):
  try:
    server, url = start_server(library)
  except Exception as exc:
    Screen(library).open()
    print(f"  {RED}Could not start the web pages: {exc}{RESET}\n")
    pause()
    return

  Screen(library).open()
  print(f"  {BOLD}Browser{RESET}\n")
  print(f"  {url}\n")
  if not webbrowser.open(url):
    print(f"  {DIM}Could not open the browser automatically. Open the address above.{RESET}\n")
  print(f"  {DIM}Click a manga to manage it, middle-click to open several side by side. Press ? on a page for its keys.{RESET}\n")

  try:
    pause("Press Enter or Esc here to stop it and go back...")
  finally:
    if server.jobs.busy:
      print(f"\n  {DIM}Finishing what is still running, please wait...{RESET}")
    server.shutdown()
    server.server_close()
