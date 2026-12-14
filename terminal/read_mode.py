"""Read mode: start the web side, open the browser, and stop it again on Enter."""
import webbrowser

from terminal.shared.prompts import pause
from terminal.shared.ui import BOLD, DIM, RED, RESET, Screen
from web.server import start_server


def run_read_mode(library):
  try:
    server, url = start_server(library)
  except Exception as exc:
    Screen(library).open()
    print(f"  {RED}Could not start the reader: {exc}{RESET}\n")
    pause()
    return

  Screen(library).open()
  print(f"  {BOLD}Read mode{RESET}\n")
  print(f"  {url}\n")
  if not webbrowser.open(url):
    print(f"  {DIM}Could not open the browser automatically. Open the address above.{RESET}\n")
  print(f"  {DIM}Middle-click manga to open several side by side. Reader keys: n / p chapter,{RESET}")
  print(f"  {DIM}+ / - width, f fullscreen, h hide the top bar.{RESET}\n")

  try:
    input(f"  {DIM}Press Enter here to stop reading and go back...{RESET}")
  finally:
    if server.jobs.busy:
      print(f"\n  {DIM}Finishing what is still running, please wait...{RESET}")
    server.shutdown()
    server.server_close()
