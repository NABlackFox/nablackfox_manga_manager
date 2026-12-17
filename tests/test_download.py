"""The Download page: connecting, and what must never happen with the API key. The site is a fake one on this computer."""
import contextlib
import http.client
import io
import json
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from tests import support                      # first: it keeps the real API key away from everything below
from tests.support import WebTest, make_manga, manga

import config
from core.site import connection
from web.routes import PAGES, PICTURES, READS

KEY = "secret-key-123"
DROPPED = OSError("dropped")


class FakeSite(ThreadingHTTPServer):
  """Answers every question with the same status, and remembers what it was asked."""
  daemon_threads = True

  def __init__(self, status=200, headers=None):
    self.asked = []

    class Handler(BaseHTTPRequestHandler):
      protocol_version = "HTTP/1.1"

      def log_message(self, *args):
        pass

      def do_GET(self):
        self.server.asked.append((self.path, self.headers["Authorization"]))
        body = json.dumps({"username": "somebody"}).encode()
        self.send_response(status)
        for name, value in {"Content-Length": str(len(body)), **(headers or {})}.items():
          self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    super().__init__(("127.0.0.1", 0), Handler)
    threading.Thread(target=self.serve_forever, daemon=True).start()

  def open(self):
    return self.open_at(self.server_address[1])

  @staticmethod
  def open_at(port):
    made = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    made.connect()
    return made


class DownloadTest(WebTest):
  key = KEY

  def setUp(self):
    for patch in (mock.patch.object(config, "NHENTAI_API_KEY", self.key), mock.patch.object(connection, "PAUSE_SECONDS", 0.01)):
      patch.start()
      self.addCleanup(patch.stop)
    support.outside.clear()
    super().setUp()

  def site(self, status=200, headers=None):
    site = FakeSite(status, headers)
    self.addCleanup(site.server_close)
    self.addCleanup(site.shutdown)
    return site

  def opening(self, *results):
    """What happens at each try to open a connection: an error, or a function that opens one."""
    results = list(results)

    def open_connection():
      result = results.pop(0)
      if isinstance(result, Exception):
        raise result
      return result()
    patch = mock.patch.object(connection, "open_connection", side_effect=open_connection)
    self.addCleanup(patch.stop)
    return patch.start()

  def state(self):
    return self.ok("/api/download/state")

  def connect(self):
    """Press Connect and wait until it is decided."""
    self.ok("/api/download/connect", {})
    for _ in range(200):
      state = self.state()
      if state["state"] != "connecting":
        return state
      time.sleep(0.02)
    self.fail("It is still connecting")


class ConnectTest(DownloadTest):
  def test_connect_and_disconnect(self):
    site = self.site()
    opened = self.opening(site.open)
    self.assertEqual({"state": "off"}, self.state())
    self.assertEqual("connected", self.connect()["state"])
    self.assertEqual([("/api/v2/user", "Key " + KEY)], site.asked)
    self.assertEqual("connected", self.connect()["state"])                  # pressing it again asks nothing
    self.assertEqual((1, 1), (opened.call_count, len(site.asked)))
    self.assertEqual({"state": "off"}, self.ok("/api/download/disconnect", {}))

  def test_dropped_connections_are_tried_again(self):
    site = self.site()
    opened = self.opening(DROPPED, ssl.SSLError("handshake"), TimeoutError(), site.open)
    self.assertEqual("connected", self.connect()["state"])
    self.assertEqual((4, 1), (opened.call_count, len(site.asked)))

  def test_gives_up(self):
    opened = self.opening(*[DROPPED] * 20)
    self.assertEqual({"state": "unreachable"}, self.connect())
    self.assertEqual(connection.TRIES, opened.call_count)
    self.connect()                                                          # a new click starts again
    self.assertEqual(2 * connection.TRIES, opened.call_count)

  def test_cancel(self):
    site, go = self.site(), threading.Event()
    self.addCleanup(go.set)

    def slow():
      go.wait(5)
      return site.open()
    opened = self.opening(slow)
    for _ in range(5):                                                      # many clicks are one try
      self.assertEqual({"state": "connecting", "number": 1, "of": connection.TRIES}, self.ok("/api/download/connect", {}))
    self.assertEqual({"state": "off"}, self.ok("/api/download/disconnect", {}))
    go.set()
    time.sleep(0.2)
    self.assertEqual({"state": "off"}, self.state())
    self.assertEqual((1, []), (opened.call_count, site.asked))              # the key was not sent any more

  def test_answers_are_never_tried_again(self):
    for status, state in ((401, {"state": "bad_key"}), (403, {"state": "refused"}), (503, {"state": "problem", "status": 503})):
      site = self.site(status)
      self.opening(site.open)
      self.assertEqual(state, self.connect())
      self.assertEqual(1, len(site.asked), status)

  def test_too_many_requests(self):
    for header, wait in (({"Retry-After": "30"}, 30), ({}, 60), ({"Retry-After": "soon"}, 60), ({"Retry-After": "999999"}, connection.MAX_WAIT)):
      site = self.site(429, header)
      self.server.site = connection.Site(KEY)
      opened = self.opening(site.open)
      state = self.connect()
      self.assertEqual("busy", state["state"])
      self.assertTrue(wait - 5 <= state["wait"] <= wait, (header, state))
      self.ok("/api/download/disconnect", {})
      self.assertEqual("busy", self.connect()["state"])                     # no way around the wait
      self.assertEqual((1, 1), (opened.call_count, len(site.asked)))


class KeyTest(DownloadTest):
  def test_redirect_is_not_followed(self):
    other = self.site()
    site = self.site(302, {"Location": f"http://127.0.0.1:{other.server_address[1]}/"})
    self.opening(site.open)
    self.assertEqual({"state": "problem", "status": 302}, self.connect())
    self.assertEqual([], other.asked)

  def test_wrong_certificate(self):
    opened = self.opening(ssl.SSLCertVerificationError("wrong"))
    self.assertEqual({"state": "unsafe"}, self.connect())
    self.assertEqual(1, opened.call_count)

  def test_certificate_is_checked(self):
    """The real way to connect: only to the site, encrypted, and the certificate has to fit."""
    with mock.patch("http.client.HTTPSConnection") as made:
      connection.open_connection()
    safe = made.call_args.kwargs["context"]
    self.assertEqual(("nhentai.net",), made.call_args.args)
    self.assertEqual((ssl.CERT_REQUIRED, True), (safe.verify_mode, safe.check_hostname))
    self.assertGreaterEqual(safe.minimum_version, ssl.TLSVersion.TLSv1_2)

  def test_broken_key_is_not_sent(self):
    opened = self.opening(*[DROPPED] * 5)
    for key in ("two words", "line\nbreak", "kéy"):
      self.server.site = connection.Site(key)
      self.assertEqual({"state": "bad_key"}, self.connect())
    self.assertEqual(0, opened.call_count)

  def test_key_is_never_shown(self):
    """Also not when something unexpected goes wrong with the key in the text of the error."""
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(shown):
      for result in (self.site().open, self.site(401).open, self.site(500).open, ValueError(f"Invalid header value 'Key {KEY}'"), DROPPED):
        self.server.site = connection.Site(KEY)
        self.opening(result, *[DROPPED] * 10)
        shown.write(json.dumps(self.connect()))
        shown.write(self.ok("/download").decode())
    self.assertIn("connected", shown.getvalue())
    self.assertNotIn(KEY, shown.getvalue())

  def test_nothing_connects_by_itself(self):
    make_manga("Alpha", "Book", 2)
    opened = self.opening()
    for path in [*PAGES, *READS, *PICTURES]:
      self.ask(path + manga("Alpha", "Book") + "&i=0")
    self.assertEqual((0, []), (opened.call_count, support.outside))
    self.assertEqual({"state": "off"}, self.state())

  def test_other_websites(self):
    """Another website can neither press Connect nor show our pages inside its own."""
    opened = self.opening()
    for headers in ({"Origin": "http://evil.example"}, {"Host": "evil.example"}):
      self.assertEqual(403, self.ask("/api/download/connect", b"", headers)[0])
    self.assertEqual(415, self.ask("/api/download/connect", b"", {"Content-Type": "text/plain"})[0])
    self.assertEqual(404, self.ask("/api/download/connect")[0])             # a link or a picture cannot do it
    self.assertEqual(0, opened.call_count)
    request = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
    request.request("GET", "/download")
    self.assertEqual("DENY", request.getresponse().getheader("X-Frame-Options"))
    request.close()


class NoKeyTest(DownloadTest):
  key = ""

  def test_no_key(self):
    opened = self.opening()
    self.assertIn("download.js", self.ok("/download").decode())
    self.assertEqual({"state": "no_key"}, self.connect())
    self.assertEqual({"state": "no_key"}, self.ok("/api/download/disconnect", {}))
    self.assertEqual(0, opened.call_count)
