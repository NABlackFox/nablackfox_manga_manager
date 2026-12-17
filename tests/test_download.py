"""The Download page: connecting, searching, covers, and what must never happen with the API key. The site is a fake one on this computer."""
import contextlib
import http.client
import io
import json
import ssl
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from tests import support                      # first: it keeps the real API key away from everything below
from tests.support import DOWNLOADS, LIBRARY, WebTest, make_manga, make_zip, manga, picture, snapshot

import config
from core.site import connection, covers, search
from web.download.download import Downloader
from web.routes import PAGES, PICTURES, READS, SITE_PICTURES

KEY = "secret-key-123"
DROPPED = OSError("dropped")


class FakeSite(ThreadingHTTPServer):
  """Answers every question with the same status, or with what answers[path] says, and remembers what it was asked."""
  daemon_threads = True

  def __init__(self, status=200, headers=None):
    self.asked = []
    self.answers = {}              # path -> (status, body), or a list of them: one for each time it is asked

    class Handler(BaseHTTPRequestHandler):
      protocol_version = "HTTP/1.1"

      def log_message(self, *args):
        pass

      def do_GET(self):
        self.server.asked.append((self.path, self.headers["Authorization"]))
        answer = self.server.answers.get(urlsplit(self.path).path, (status, {"username": "somebody"}))
        code, body = answer.pop(0) if isinstance(answer, list) else answer
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        for name, value in {"Content-Length": str(len(body)), **(headers or {})}.items():
          self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    super().__init__(("127.0.0.1", 0), Handler)
    threading.Thread(target=self.serve_forever, args=(0.02,), daemon=True).start()      # 0.02: stops quickly

  def handle_error(self, request, client_address):
    pass                           # the program closed a connection, which is often what a test is about

  def open(self, host=None):
    return self.open_at(self.server_address[1])

  @staticmethod
  def open_at(port):
    made = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    made.connect()
    return made


class DownloadTest(WebTest):
  key = KEY

  def setUp(self):
    for patch in (mock.patch.object(config, "NHENTAI_API_KEY", self.key), mock.patch.object(connection, "PAUSE_SECONDS", 0.01),
                  mock.patch.object(covers, "PAUSE_SECONDS", 0.01)):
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

    def open_connection(host):
      result = results.pop(0)
      if isinstance(result, Exception):
        raise result
      return result()
    patch = mock.patch.object(connection, "open_connection", side_effect=open_connection)
    self.addCleanup(patch.stop)
    return patch.start()

  def restart(self, key):
    """As if the program was started again with this key."""
    self.server.downloader.close()
    self.server.downloader = Downloader(key)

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

    def slow():      # opening takes a while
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
      self.restart(KEY)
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
      connection.open_connection("nhentai.net")
      for host in ("evil.example", "nhentai.net.evil.example", "evilnhentai.net", "t1.nhentai.net:1", "nhentai.net\n"):
        with self.assertRaises(ValueError):
          connection.open_connection(host)
    made.assert_called_once()
    safe = made.call_args.kwargs["context"]
    self.assertEqual(("nhentai.net",), made.call_args.args)
    self.assertEqual((ssl.CERT_REQUIRED, True), (safe.verify_mode, safe.check_hostname))
    self.assertGreaterEqual(safe.minimum_version, ssl.TLSVersion.TLSv1_2)

  def test_broken_key_is_not_sent(self):
    opened = self.opening(*[DROPPED] * 5)
    for key in ("two words", "line\nbreak", "kéy"):
      self.restart(key)
      self.assertEqual({"state": "bad_key"}, self.connect())
    self.assertEqual(0, opened.call_count)

  def test_key_is_never_shown(self):
    """Also not when something unexpected goes wrong with the key in the text of the error."""
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown), contextlib.redirect_stderr(shown):
      for result in (self.site().open, self.site(401).open, self.site(500).open, ValueError(f"Invalid header value 'Key {KEY}'"), DROPPED):
        self.restart(KEY)
        self.opening(result, *[DROPPED] * 10)
        shown.write(json.dumps(self.connect()))
        shown.write(self.ok("/download").decode())
    self.assertIn("connected", shown.getvalue())
    self.assertNotIn(KEY, shown.getvalue())

  def test_nothing_connects_by_itself(self):
    make_manga("Alpha", "Book", 2)
    opened = self.opening()
    for path in [*PAGES, *READS, *PICTURES, *SITE_PICTURES]:
      self.ask(path + manga("Alpha", "Book") + "&i=0")
    self.assertEqual((0, []), (opened.call_count, support.outside))
    self.assertEqual({"state": "off"}, self.state())

  def test_other_websites(self):
    """Another website can neither press Connect nor show our pages inside its own."""
    opened = self.opening()
    for headers in ({"Origin": "http://evil.example"}, {"Host": "evil.example"}):
      self.assertEqual(403, self.ask("/api/download/connect", b"", headers)[0])
    self.assertEqual(415, self.ask("/api/download/connect", b"", {"Content-Type": "text/plain"})[0])
    for path in ("/api/download/connect", "/api/download/search"):           # a link or a picture cannot do it
      self.assertEqual(404, self.ask(path)[0])
    self.assertEqual(403, self.ask("/api/download/cover?id=1", headers={"Sec-Fetch-Site": "cross-site"})[0])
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


def found(number, **more):
  return {"id": number, "media_id": "1", "english_title": f"Manga {number}", "japanese_title": None, "num_pages": 20, "num_favorites": 3,
          "thumbnail": f"galleries/{number}/thumb.webp", "thumbnail_width": 1, "thumbnail_height": 1, "tag_ids": [], "blacklisted": False, **more}


def results(*items, pages=1):
  return 200, {"result": list(items), "num_pages": pages, "per_page": 25, "total": len(items)}


class SearchTest(DownloadTest):
  """Connected to a fake site. self.fake.answers says what it answers."""

  def setUp(self):
    super().setUp()
    self.fake, self.hosts = self.site(), []
    self.fake.answers["/api/v2/cdn"] = (200, {"image_servers": [], "thumb_servers": ["https://t1.nhentai.net", "https://t2.nhentai.net"]})
    self.fake.answers["/api/v2/search"] = results(found(1), found(2))

    def open_connection(host):
      self.hosts.append(host)
      return self.fake.open()
    patch = mock.patch.object(connection, "open_connection", side_effect=open_connection)
    patch.start()
    self.addCleanup(patch.stop)
    self.assertEqual("connected", self.connect()["state"])

  def search(self, text="Some One", kind="artist", **more):
    return self.ok("/api/download/search", {"text": text, "kind": kind, **more})

  def asked(self, path="/api/v2/search"):
    """What was asked at an address: [{"query": ..., "page": ...}]"""
    return [{key: values[0] for key, values in parse_qs(urlsplit(at).query).items()} for at, _ in self.fake.asked if urlsplit(at).path == path]

  def ids(self, answer):
    return [item["id"] for item in answer["manga"]]

  def test_search(self):
    self.fake.answers["/api/v2/search"] = results(found(1, english_title="  The\n Book "), found(2, english_title="", japanese_title="本"), pages=3)
    answer = self.search()
    self.assertEqual({"id": 1, "title": "The Book", "pages": 20, "favorites": 3, "cover": True, "have": None}, answer["manga"][0])
    self.assertEqual(("本", 0, 2, True), (answer["manga"][1]["title"], answer["hidden"], answer["total"], answer["more"]))
    self.assertFalse(self.search(page=3)["more"])
    self.search("a group", "group")
    self.search('say "hi" -x', "text", hide='bad tag, 12345,, "other"')
    self.assertEqual([('artist:"Some One"', "1"), ('artist:"Some One"', "3"), ('group:"a group"', "1"), ('"say hi -x" -tag:"bad tag" -tag:"other"', "1")],
                     [(one["query"], one["page"]) for one in self.asked()])

  def test_wrong_questions(self):
    for data, says in (({"text": ' " '}, "Type a name first."), ({"text": 5}, "Bad request."), ({"kind": "x"}, "Bad request."),
                       ({"page": 0}, "Bad request."), ({"page": "1"}, "Bad request."), ({"hide": []}, "Bad request.")):
      self.refused(400, "/api/download/search", {"text": "a", "kind": "artist", **data}, says)
    self.assertEqual([], self.asked())

  def test_hidden(self):
    self.fake.answers["/api/v2/search"] = results(found(1, tag_ids=[7, 8]), found(2, blacklisted=True), found(3, tag_ids=[9]))
    self.assertEqual([1, 2, 3], self.ids(self.search()))
    self.assertEqual([2, 3], self.ids(self.search(hide="8")))
    answer = self.search(hide="8", account=True)
    self.assertEqual(([3], 2), (self.ids(answer), answer["hidden"]))

  def test_already_here(self):
    folder = make_manga("Alpha", "Book", 1, meta={"id": 1, "ids": [1, 2]})
    make_manga("Alpha", "nhentai-3 Old", 1)
    make_zip(DOWNLOADS, "nhentai-4 - Waiting.zip")
    make_zip(LIBRARY / "Alpha", "nhentai-5.zip")
    self.fake.answers["/api/v2/search"] = results(*(found(number) for number in range(1, 7)))
    have = lambda: [item["have"] for item in self.search()["manga"]]
    self.assertEqual(["library", "library", "library", "zip", "zip", None], have())
    (folder / "meta.json").write_text(json.dumps({"id": 6, "x": "changed"}), encoding="utf-8")
    self.assertEqual([None, None, "library", "zip", "zip", "library"], have())
    self.assertEqual(1, len(self.asked()))                                  # the site was asked only once

  def test_strange_answers(self):
    self.fake.answers["/api/v2/search"] = results(5, {}, found("7"), found(True), found(-1), found(8, english_title=None, tag_ids=None, thumbnail=None, num_pages="x"))
    self.assertEqual([{"id": 8, "title": "#8", "pages": 0, "favorites": 3, "cover": False, "have": None}], self.search()["manga"])
    for number, body in enumerate((b"<html>", [], {"result": 5}, b"[" * 100_000)):
      self.fake.answers["/api/v2/search"] = (200, body)
      self.refused(502, "/api/download/search", {"text": f"x{number}", "kind": "artist"}, "The site has a problem")
    self.assertEqual("connected", self.state()["state"])

  def test_not_too_fast(self):
    for number in range(search.PER_MINUTE):
      self.search(f"name {number}")
    self.refused(429, "/api/download/search", {"text": "one more", "kind": "artist"}, "Wait ")
    self.search("name 0")                                                   # this one is remembered
    self.assertEqual(search.PER_MINUTE, len(self.asked()))

  def test_dropped_while_connected(self):
    """The site closes a connection that was not used for a while. The search opens a new one."""
    self.server.downloader.site._connection.sock.close()
    self.assertEqual([1, 2], self.ids(self.search()))
    with mock.patch.object(connection, "open_connection", side_effect=DROPPED) as opened:
      self.server.downloader.site._connection.sock.close()
      self.refused(502, "/api/download/search", {"text": "other", "kind": "artist"}, "could not be reached")
      self.assertEqual(connection.TRIES, opened.call_count)
    self.assertEqual({"state": "unreachable"}, self.state())

  def test_site_says_stop(self):
    for status, state in ((429, "busy"), (401, "bad_key"), (403, "connected"), (500, "connected")):
      self.restart(KEY)
      self.connect()
      self.fake.answers["/api/v2/search"] = (status, {})
      before = len(self.asked())
      self.refused(502, "/api/download/search", {"text": "a", "kind": "artist"})
      self.assertEqual((state, before + 1), (self.state()["state"], len(self.asked())), status)

  def test_not_connected(self):
    self.ok("/api/download/disconnect", {})
    self.refused(502, "/api/download/search", {"text": "a", "kind": "artist"}, "Press Connect first")
    self.assertEqual([], self.asked())

  # ---------- covers ----------

  def cover(self, number, status=200):
    got, body = self.ask(f"/api/download/cover?id={number}")
    self.assertEqual(status, got, number)
    return body

  def asked_covers(self):
    return [(path, key) for path, key in self.fake.asked if path.startswith("/galleries/")]

  def test_covers(self):
    self.fake.answers["/galleries/1/thumb.webp"] = (200, picture("one"))
    self.fake.answers["/galleries/2/thumb.webp"] = (200, picture("two", "WEBP"))
    before = snapshot()
    self.search()
    self.assertEqual((picture("one"), picture("two", "WEBP"), picture("one")), (self.cover(1), self.cover(2), self.cover(1)))
    self.assertEqual([("/galleries/1/thumb.webp", None), ("/galleries/2/thumb.webp", None)], self.asked_covers())      # without the key, and once
    self.search("other")
    self.assertEqual(1, len(self.asked("/api/v2/cdn")))
    self.assertEqual(["nhentai.net", "t1.nhentai.net"], [host.replace("t2", "t1") for host in self.hosts])             # one connection for both covers
    headers = self.headers("/api/download/cover?id=1")
    self.assertEqual(("no-store", "image/png"), (headers["Cache-Control"], headers["Content-Type"]))
    self.assertEqual(before, snapshot())                                    # nothing was saved on the disk

  def headers(self, path):
    asking = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
    asking.request("GET", path)
    answer = asking.getresponse()
    answer.read()
    asking.close()
    return answer.headers

  def test_cover_is_tried_again(self):
    self.fake.answers["/galleries/1/thumb.webp"] = (200, picture("one"))
    self.search()
    self.opening(DROPPED, TimeoutError(), self.fake.open)
    self.assertEqual(picture("one"), self.cover(1))
    self.opening(*[DROPPED] * 10)
    self.server.downloader.covers.close_idle()
    self.cover(2, 404)
    self.assertEqual("connected", self.state()["state"])                    # a missing cover is no reason to stop

  def test_only_pictures(self):
    self.search()
    for body in (b"<script>alert(1)</script>", b"", b"\x89PNG broken", picture("rare", "TIFF")):
      self.fake.answers["/galleries/1/thumb.webp"] = (200, body)
      self.cover(1, 404)
    with mock.patch.object(covers, "MAX_COVER", 10):
      self.fake.answers["/galleries/1/thumb.webp"] = (200, picture("one"))
      self.cover(1, 404)
    self.assertEqual(picture("one"), self.cover(1))

  def test_only_found_covers(self):
    """No address from outside is ever used: not from the browser, and not a strange one from the site."""
    paths = ("https://evil.example/a.png", "//evil.example/a.png", "../a.png", "a b.png", "a.png?x=1", "a.png\r\nX: y", 5, "")
    self.fake.answers["/api/v2/search"] = results(*(found(number, thumbnail=path) for number, path in enumerate(paths, start=1)))
    shown = [item["id"] for item in self.search()["manga"] if item["cover"]]
    self.assertEqual([2], shown)                                            # becomes a path on the server of the site
    for number in (1, 3, 4, 5, 6, 7, 8, 99, "x", ""):
      self.cover(number, 404)
    self.assertEqual([], [path for path, _ in self.fake.asked if not path.startswith("/api/")])

  def test_strange_servers(self):
    for servers in (["https://evil.example", "http://t1.nhentai.net", "https://t1.nhentai.net@evil.example", "https://t1.nhentai.net:99", 5], "x", None):
      self.restart(KEY)
      self.connect()
      self.fake.answers["/api/v2/cdn"] = (200, {"thumb_servers": servers})
      self.assertEqual([False, False], [item["cover"] for item in self.search()["manga"]])
      self.cover(1, 404)
    self.assertEqual({"nhentai.net"}, set(self.hosts))

  def test_memory_is_limited(self):
    for number in (1, 2):
      self.fake.answers[f"/galleries/{number}/thumb.webp"] = (200, picture(str(number)))
    self.search()
    with mock.patch.object(covers, "MAX_MEMORY", max(len(picture("1")), len(picture("2")))):
      for number in (1, 2, 2, 1):
        self.cover(number)
    self.assertEqual(3, len(self.asked_covers()))                           # 1 had to go for 2, and was asked again

  def test_too_many_covers(self):
    self.search()
    self.fake.answers["/galleries/1/thumb.webp"] = (429, {})
    self.cover(1, 404)
    self.assertEqual("busy", self.state()["state"])
    self.cover(2, 404)
    self.assertEqual(1, len(self.asked_covers()))

  def test_no_covers_after_disconnect(self):
    self.search()
    self.ok("/api/download/disconnect", {})
    self.cover(1, 404)
    self.assertEqual([], self.asked_covers())
