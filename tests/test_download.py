"""The Download page: connecting, searching, covers, previews, downloading, and what must never happen with the API key. The site is a fake one on this computer."""
import contextlib
import http.client
import io
import json
import ssl
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from tests import support                      # first: it keeps the real API key away from everything below
from tests.support import DOWNLOADS, LIBRARY, WebTest, chapters, make_manga, make_zip, manga, meta_of, names, picture, saving_fails, snapshot

import config
from core.site import connection, covers, downloads, search, suggest
from web.download.download import Downloader
from web.routes import PAGES, PICTURES, READS, SITE_PICTURES

KEY = "secret-key-123"
DROPPED = OSError("dropped")


class FakeSite(ThreadingHTTPServer):
  """Answers every question with the same status, or with what answers[path] says, and remembers what it was asked."""
  daemon_threads = True

  def __init__(self, status=200, headers=None):
    self.asked = []
    self.bodies = []               # (path, what was sent as JSON)
    self.answers = {}              # path -> (status, body), or a list of them: one for each time it is asked
    self.gates = {}                # path -> Event: send the first half of the answer, and the rest when it is set
    self.cut = set()               # paths whose answer ends in the middle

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
        path, half = urlsplit(self.path).path, len(body) // 2
        self.wfile.write(body[:half])
        if path in self.server.cut:
          self.close_connection = True
          return
        if path in self.server.gates:
          self.server.gates[path].wait(10)
        self.wfile.write(body[half:])

      def do_POST(self):
        sent = self.rfile.read(int(self.headers["Content-Length"] or 0))
        if sent:
          self.server.bodies.append((self.path, json.loads(sent)))
        self.do_GET()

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
                  mock.patch.object(covers, "PAUSE_SECONDS", 0.01),
                  mock.patch.object(downloads, "PAUSE_SECONDS", 0.01)):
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
    for path in ("/api/download/connect", "/api/download/search", "/api/download/recent", "/api/download/preview", "/api/download/add", "/api/download/resume",
                 "/api/admin/info/run"):                                    # a link or a picture cannot do it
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


class ConnectedTest(DownloadTest):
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


class SearchTest(ConnectedTest):
  def test_search(self):
    self.fake.answers["/api/v2/search"] = results(found(1, english_title="  The\n Book "), found(2, english_title="", japanese_title="本"), pages=3)
    answer = self.search()
    self.assertEqual({"id": 1, "title": "The Book", "pages": 20, "favorites": 3, "language": None, "cover": True, "have": None, "author": None},
                     answer["manga"][0])
    self.assertEqual(("本", 0, 2, True), (answer["manga"][1]["title"], answer["hidden"], answer["total"], answer["more"]))
    self.assertFalse(self.search(page=3)["more"])
    self.search("a group", "group")
    self.search('say "hi" -x', "text", hide='bad tag, 12345,, "other"')
    self.assertEqual([('artist:"Some One"', "1"), ('artist:"Some One"', "3"), ('group:"a group"', "1"), ('"say hi -x" -tag:"bad tag" -tag:"other"', "1")],
                     [(one["query"], one["page"]) for one in self.asked()])

  def test_wrong_questions(self):
    for data, says in (({"text": ' " '}, "Type a name first."), ({"text": 5}, "Bad request."), ({"kind": "x"}, "Bad request."), ({"kind": []}, "Bad request."),
                       ({"sort": "x"}, "Bad request."), ({"sort": []}, "Bad request."), ({"language": "x"}, "Bad request."), ({"language": 5}, "Bad request."),
                       ({"page": 0}, "Bad request."), ({"page": "1"}, "Bad request."), ({"hide": []}, "Bad request.")):
      self.refused(400, "/api/download/search", {"text": "a", "kind": "artist", **data}, says)
    self.assertEqual([], self.asked())

  def test_sort_and_language(self):
    self.search(sort="popular-week", language="english", hide="bad tag")
    self.search(language="english", hide="bad tag")                         # another order is another answer
    self.search(sort="popular-week", language="english", hide="bad tag")    # this one is remembered
    self.assertEqual([('artist:"Some One" language:english -tag:"bad tag"', sort, "1") for sort in ("popular-week", "date")],
                     [(one["query"], one["sort"], one["page"]) for one in self.asked()])

  def test_like_on_the_site(self):
    """What is typed is the search. Only what the site could not read is repaired."""
    for text, more, query in (
        ('tag:"two words"  -artist:other pages:>20', {"language": "english", "hide": "bad tag"},
         'tag:"two words" -artist:other pages:>20 language:english -tag:"bad tag"'),
        ('word tag:"two wor', {}, 'word tag:"two wor"'),
        ('-tag:"two words" -other', {}, 'pages:>0 -tag:"two words" -other'),
        ("-other", {"language": "english"}, "-other language:english"),
        ("language:japanese tag:a", {"language": "english"}, "language:japanese tag:a"),
        ("-language:japanese", {"language": "english"}, "-language:japanese language:english")):
      self.search(text, "site", **more)
      self.assertEqual(query, self.asked()[-1]["query"])
    self.refused(400, "/api/download/search", {"text": ' "" - ', "kind": "site"}, "Type a name first.")

  def test_suggestions(self):
    """Directly from the site every time: nothing is remembered."""
    path = "/api/v2/tags/search"
    good = {"id": 1, "type": "tag", "name": "two words", "slug": "two-words", "url": "/", "count": 1234}
    self.fake.answers[path] = 200, [good, {**good, "type": "x"}, {**good, "type": []}, {**good, "name": 5}, {**good, "name": ' " '}, "x", {**good, "type": "artist", "count": "x"}]
    for _ in range(2):
      self.assertEqual({"tags": [{"kind": "tag", "name": "two words", "count": 1234}, {"kind": "artist", "name": "two words", "count": 0}]},
                       self.ok("/api/download/suggest", {"text": 'two "w', "kind": "tag"}))
    self.ok("/api/download/suggest", {"text": "two", "kind": None})
    self.assertEqual({"tags": []}, self.ok("/api/download/suggest", {"text": "t"}))
    self.assertEqual([(path, {"type": kind, "query": text, "limit": 10}) for kind, text in (("tag", "two w"), ("tag", "two w"), (None, "two"))], self.fake.bodies)
    for data in ({}, {"text": 5}, {"text": "two", "kind": "x"}, {"text": "two", "kind": []}):
      self.refused(400, "/api/download/suggest", data, "Bad request.")
    self.fake.answers[path] = 200, {"x": 1}
    self.refused(502, "/api/download/suggest", {"text": "two"}, "The site has a problem")
    self.ok("/api/download/disconnect", {})
    self.refused(502, "/api/download/suggest", {"text": "two"}, "You are not connected")
    self.assertEqual(4, len(self.fake.bodies))

  def test_suggestions_have_a_limit_of_their_own(self):
    self.fake.answers["/api/v2/tags/search"] = 200, []
    for _ in range(suggest.PER_MINUTE):
      self.ok("/api/download/suggest", {"text": "two"})
    self.refused(429, "/api/download/suggest", {"text": "two"}, "Wait")
    self.assertEqual(suggest.PER_MINUTE, len(self.fake.bodies))
    self.search()
    self.assertEqual(1, len(self.asked()))

  def test_language(self):
    """Also shown when the manga has more tags around it, like "translated"."""
    self.fake.answers["/api/v2/search"] = results(found(1, tag_ids=[5, 12227, 17249]), found(2, tag_ids=[6346]), found(3, tag_ids=[29963, 1]), found(4, tag_ids=[17249]))
    self.assertEqual(["english", "japanese", "chinese", None], [item["language"] for item in self.search()["manga"]])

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

  def test_authors_who_are_here(self):
    """By the tags that belong to an author folder, or else by the title, like a zip."""
    artist, group = (lambda number, name: {"id": number, "type": "artist", "name": name}), {"id": 31, "type": "group", "name": "circle x"}
    for author, *books in (("Alpha", [artist(11, "somebody"), artist(12, "helper")], [artist(11, "somebody")]),      # who helped once does not count
                           ("Circle X", [artist(21, "one"), group], [artist(22, "two"), group]),                     # no artist in common: the group
                           ("Beta", [artist(41, "beta"), artist(42, "other")]), ("Gamma", ["x", {"type": "artist"}, artist("5", "x"), artist(5, None)])):
      for number, tags in enumerate(books):
        make_manga(author, f"Book {number}", 1, meta={"id": 900, "tags": tags})
    expected = ((dict(tag_ids=[7, 11]), "Alpha"), (dict(tag_ids=[12]), None), (dict(tag_ids=[31]), "Circle X"), (dict(tag_ids=[21]), None), (dict(tag_ids=[41]), "Beta"),
                (dict(tag_ids=[42]), None), (dict(tag_ids=[42, 11]), "Alpha"), (dict(english_title="(C9) [Circle (Gamma Ray)] Book"), "Gamma"),
                (dict(english_title="[Gamma Ray] Book"), None), (dict(english_title="Gamma"), None), (dict(tag_ids=[5]), None))
    self.fake.answers["/api/v2/search"] = results(*(found(number, **more) for number, (more, _) in enumerate(expected, start=1)))
    self.assertEqual([author for _, author in expected], [item["author"] for item in self.search()["manga"]])

  def test_strange_answers(self):
    self.fake.answers["/api/v2/search"] = results(5, {}, found("7"), found(True), found(-1), found(8, english_title=None, tag_ids=None, thumbnail=None, num_pages="x"))
    self.assertEqual([{"id": 8, "title": "#8", "pages": 0, "favorites": 3, "language": None, "cover": False, "have": None, "author": None}],
                     self.search()["manga"])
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

  # ---------- the newest manga ----------

  def recent(self, **more):
    return self.ok("/api/download/recent", more)

  def test_recent(self):
    self.fake.answers["/api/v2/galleries"] = results(found(9, tag_ids=[6346]), found(8, tag_ids=[5]), found(7, blacklisted=True), pages=2)
    make_manga("Alpha", "nhentai-9 Old", 1)
    answer = self.recent(hide="5", account=True)
    self.assertEqual({"id": 9, "title": "Manga 9", "pages": 20, "favorites": 3, "language": "japanese", "cover": True, "have": "library", "author": None},
                     answer["manga"][0])
    self.assertEqual(([9], 2, True), (self.ids(answer), answer["hidden"], answer["more"]))
    self.assertFalse(self.recent(page=2)["more"])
    self.assertEqual([{"page": "1", "per_page": "100"}, {"page": "2", "per_page": "100"}], self.asked("/api/v2/galleries"))
    self.assertEqual([], self.asked())

  def test_recent_with_a_filter(self):
    """Only a search can choose a language or leave tags out by name."""
    self.assertEqual([1, 2], self.ids(self.recent(language="english")))
    self.recent(language="chinese", hide="bad tag, 5", page=2)
    self.recent(hide="bad tag")
    self.assertEqual([("language:english", "1"), ('language:chinese -tag:"bad tag"', "2"), ('pages:>0 -tag:"bad tag"', "1")],
                     [(one["query"], one["page"]) for one in self.asked()])
    self.assertEqual([], self.asked("/api/v2/galleries"))

  def test_recent_is_not_remembered(self):
    """An old page 2 after a new page 1 would leave out manga. It counts like a search."""
    self.fake.answers["/api/v2/galleries"] = [results(found(1)), results(found(2), found(1))]
    self.assertEqual([[1], [2, 1]], [self.ids(self.recent()), self.ids(self.recent())])
    for number in range(search.PER_MINUTE - 2):
      self.search(f"name {number}")
    self.refused(429, "/api/download/recent", {}, "Wait ")

  def test_recent_wrong_questions(self):
    for data in ({"language": "x"}, {"language": 5}, {"language": []}, {"page": 0}, {"page": "1"}, {"hide": []}):
      self.refused(400, "/api/download/recent", data, "Bad request.")
    self.ok("/api/download/disconnect", {})
    self.refused(502, "/api/download/recent", {}, "Press Connect first")
    self.assertEqual([], self.asked("/api/v2/galleries"))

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


class PreviewTest(ConnectedTest):
  """Manga 1 has three pages. The search has found 1 and 2."""

  def setUp(self):
    super().setUp()
    self.offer(1, *(f"galleries/1/{number}t.jpg" for number in (1, 2, 3)))
    for number in (1, 2, 3):
      self.fake.answers[f"/galleries/1/{number}t.jpg"] = (200, picture(f"small {number}"))
    self.search()

  def offer(self, gallery_id, *thumbnails):
    self.fake.answers[f"/api/v2/galleries/{gallery_id}"] = (200, {"id": gallery_id, "pages": [
        {"number": number, "path": f"galleries/{gallery_id}/{number}.jpg", "thumbnail": path} for number, path in enumerate(thumbnails, start=1)]})

  def preview(self, gallery_id=1):
    return self.ok("/api/download/preview", {"id": gallery_id})["pages"]

  def thumb(self, page, gallery_id=1, status=200):
    got, body = self.ask(f"/api/download/thumb?id={gallery_id}&page={page}")
    self.assertEqual(status, got, page)
    return body

  def asked_pictures(self):
    return [(path, key) for path, key in self.fake.asked if path.startswith("/galleries/")]

  def test_preview(self):
    before = snapshot()
    self.assertEqual([True] * 3, self.preview())
    self.assertEqual([], self.asked_pictures())                             # only what is looked at is fetched
    self.assertEqual([picture("small 3"), picture("small 1"), picture("small 3")], [self.thumb(3), self.thumb(1), self.thumb(3)])
    self.assertEqual([("/galleries/1/3t.jpg", None), ("/galleries/1/1t.jpg", None)], self.asked_pictures())           # without the key, and once
    self.assertEqual([True] * 3, self.preview())
    self.assertEqual(1, len(self.asked("/api/v2/galleries/1")))
    self.assertEqual(before, snapshot())

  def test_names(self):
    """The artists and groups come with the preview, in the form that a search takes. They are also remembered."""
    tag = lambda kind, name: {"id": 1, "type": kind, "name": name}
    about = lambda: self.ok("/api/download/preview", {"id": 1})
    self.assertEqual(([], []), (about()["artists"], about()["groups"]))     # the site said nothing about tags
    self.fake.answers["/api/v2/galleries/2"] = (200, {"pages": [{"thumbnail": "a.jpg"}], "tags": [
        tag("artist", "some one"), tag("tag", "x"), tag("group", ' the "circle" '), tag("artist", "other"), tag("artist", "some one"),
        tag("artist", 5), tag("artist", " "), {"type": "artist"}, "x", None]})
    for _ in range(2):
      self.assertEqual({"pages": [True], "artists": ["some one", "other"], "groups": ["the circle"], "from_title": [], "tags": [["tag", ["x"]]],
                        "uploaded": None, "favorites": None}, self.ok("/api/download/preview", {"id": 2}))
    self.assertEqual(1, len(self.asked("/api/v2/galleries/2")))

  def test_tags(self):
    """Without the artists and groups, which are shown on their own. Strange values are left out."""
    tag = lambda kind, name: {"id": 1, "type": kind, "name": name}
    self.fake.answers["/api/v2/galleries/2"] = (200, {"pages": [{"thumbnail": "a.jpg"}], "upload_date": 5, "num_favorites": 0, "tags": [
        tag("tag", "one"), tag("language", "english"), tag("tag", ' "two"  words'), tag("tag", "one"), tag("artist", "a"), tag("category", "b"), tag("character", "c"),
        tag("parody", "d"), tag("strange", "e"), tag("tag", 5), tag([], "f")]})
    answer = self.ok("/api/download/preview", {"id": 2})
    self.assertEqual([["parody", ["d"]], ["character", ["c"]], ["language", ["english"]], ["tag", ["one", "two words"]]], answer["tags"])
    self.assertEqual((5, 0), (answer["uploaded"], answer["favorites"]))
    self.fake.answers["/api/v2/galleries/1"][1].update(upload_date="x", num_favorites=-1, tags="x")
    answer = self.ok("/api/download/preview", {"id": 1})
    self.assertEqual(([], None, None), (answer["tags"], answer["uploaded"], answer["favorites"]))

  def test_names_from_the_title(self):
    """Only when the site has no tag for the artist or the group, and never a name that is already in a tag."""
    artist, group = {"type": "artist", "name": "some one"}, {"type": "group", "name": "circle"}
    full = "(C99) [Circle (Some One)] Book [English]"
    for number, (tags, english, japanese, names) in enumerate((
        ([], full, None, ["Circle", "Some One"]), ([artist], full, None, ["Circle"]), ([group], full, None, ["Some One"]), ([artist, group], full, None, []),
        ([artist], "[Some-One] Book", None, []), ([], '[A "b", C] Book', None, ["A b", "C"]), ([], "Book [Digital]", "[作者、他] 本", ["作者", "他"]),
        ([], "Book", None, []), ([], 5, [], []), ([group], "Book", None, [])), start=100):
      with self.subTest(english=english, tags=tags):
        self.server.downloader.previews.remember(number)                    # as if it was found
        self.fake.answers[f"/api/v2/galleries/{number}"] = (200, {"pages": [{"thumbnail": "a.jpg"}], "tags": tags, "title": {"english": english, "japanese": japanese}})
        with mock.patch.object(search, "PER_MINUTE", 100):
          self.assertEqual(names, self.ok("/api/download/preview", {"id": number})["from_title"])

  def test_found_in_the_newest_manga(self):
    self.fake.answers["/api/v2/galleries"] = results(found(3))
    self.offer(3, "galleries/3/1t.jpg")
    self.ok("/api/download/recent", {})
    self.assertEqual([True], self.preview(3))

  def test_cover_and_pages_are_not_mixed_up(self):
    self.fake.answers["/galleries/1/thumb.webp"] = (200, picture("cover"))
    self.preview()
    self.assertEqual(picture("small 1"), self.thumb(1))
    self.assertEqual((200, picture("cover")), self.ask("/api/download/cover?id=1"))

  def test_only_found_manga(self):
    self.offer(99, "galleries/99/1t.jpg")
    self.refused(409, "/api/download/preview", {"id": 99}, "Search for this manga again")
    for wrong in ("1", None, True, 1.5):
      self.refused(400, "/api/download/preview", {"id": wrong}, "Bad request.")
    self.thumb(1, status=404)                                               # the preview was not opened yet
    self.preview()
    for page in (0, -1, 4, "x", ""):
      self.thumb(page, status=404)
    self.assertEqual(([], []), (self.asked("/api/v2/galleries/99"), self.asked_pictures()))
    self.assertEqual(403, self.ask("/api/download/thumb?id=1&page=1", headers={"Sec-Fetch-Site": "cross-site"})[0])

  def test_strange_answers(self):
    self.offer(1, "https://evil.example/a.png", "../a.png", 5, "a.png?x=1", "galleries/1/1t.jpg")
    self.fake.answers["/api/v2/galleries/1"][1]["pages"].append("x")
    self.assertEqual([False, False, False, False, True, False], [there and page == 5 for page, there in enumerate(self.preview(), start=1)])
    for page in (2, 3, 4, 6):
      self.thumb(page, status=404)
    self.assertEqual([], self.asked_pictures())
    for body in ([], {}, {"pages": []}, {"pages": 5}, b"<html>"):
      self.fake.answers["/api/v2/galleries/2"] = (200, body)
      self.refused(502, "/api/download/preview", {"id": 2}, "The site has a problem with this manga")
    self.assertEqual({"nhentai.net"}, set(self.hosts))
    self.assertEqual("connected", self.state()["state"])

  def test_site_does_not_have_it(self):
    self.fake.answers["/api/v2/galleries/2"] = (404, {})
    self.refused(502, "/api/download/preview", {"id": 2}, "does not have it any more")
    self.assertEqual("connected", self.state()["state"])

  def test_not_too_fast(self):
    """Searches and previews are counted together. One that is remembered does not count."""
    self.preview()
    for number in range(search.PER_MINUTE - 2):                             # the first search and the preview are two
      self.search(f"name {number}")
    self.refused(429, "/api/download/preview", {"id": 2}, "Wait ")
    self.refused(429, "/api/download/search", {"text": "one more", "kind": "artist"}, "Wait ")
    self.preview()
    self.assertEqual([], self.asked("/api/v2/galleries/2"))

  def test_after_disconnect(self):
    self.preview()
    self.thumb(1)
    self.ok("/api/download/disconnect", {})
    self.assertEqual((picture("small 1"), [True] * 3), (self.thumb(1), self.preview()))          # what is in memory
    self.thumb(2, status=404)
    self.refused(502, "/api/download/preview", {"id": 2}, "Press Connect first")
    self.assertEqual(1, len(self.asked_pictures()))


class InfoTest(ConnectedTest):
  """Admin > Fill in manga info."""

  def setUp(self):
    super().setUp()
    patch = mock.patch.object(search, "EVERY_SECONDS", 0)
    patch.start()
    self.addCleanup(patch.stop)

  TAGS = [{"id": 11, "type": "artist", "name": "alpha"}]

  def offer(self, number, **more):
    self.fake.answers[f"/api/v2/galleries/{number}"] = (200, {
        "id": number, "title": {"english": f"[Alpha] New {number}", "japanese": None, "pretty": "New"}, "upload_date": 5, "num_pages": 3, "num_favorites": 9, "scanlator": "",
        "tags": [{**self.TAGS[0], "url": "/x", "count": 5}, {"id": 12, "type": "tag"}, "x", {"id": "13", "type": "tag", "name": "y"}], "pages": [], "comments": None, **more})

  def plan(self, which, **more):
    before = snapshot()
    plan = self.ok("/api/admin/info/plan", {"which": which, **more})
    self.assertEqual((before, 0), (snapshot(), len(self.galleries_asked())))
    return [item["name"] for item in plan["manga"]], plan["no_number"], plan["broken"], plan["seconds"]

  def run_one(self, name, author="Alpha"):
    return self.ok("/api/admin/info/run" + manga(author, name), {})

  def galleries_asked(self):
    return [path.rsplit("/", 1)[1] for path, _ in self.fake.asked if path.startswith("/api/v2/galleries/")]

  def test_plan(self):
    make_manga("Alpha", "nhentai-1 - No file", 1)
    make_manga("Alpha", "Only chapters", 2, (1, 2), meta={"id": 2}, saved=True)
    make_manga("Alpha", "No artist", 1, meta={"id": 3, "tags": [{"type": "tag", "name": "x"}, "y"]})
    make_manga("Alpha", "Full", 1, meta={"id": 4, "tags": [{"type": "group", "name": "x"}]})
    make_manga("Beta", "No number", 1)
    (make_manga("Beta", "nhentai-5 - Broken", 1) / "meta.json").write_text("{", encoding="utf-8")
    (LIBRARY / "Beta" / "nhentai-6 - Empty").mkdir()
    self.assertEqual((["nhentai-1 - No file", "Only chapters"], 1, 1, 15), self.plan("missing"))
    self.assertEqual((["nhentai-1 - No file", "No artist", "Only chapters"], 1, 1, 22), self.plan("no_maker"))
    self.assertEqual((["Full", "nhentai-1 - No file", "No artist", "Only chapters"], 0, 0, 30), self.plan("author", author="Alpha"))
    for data, says in (({"which": "author", "author": "Nobody"}, "Choose one"), ({"which": "author"}, "Choose one"), ({"which": "x"}, "Bad request."), ({}, "Bad request.")):
      self.refused(400, "/api/admin/info/plan", data, says)

  def test_fill(self):
    folder = make_manga("Alpha", "nhentai-1 - Old", 3, (1, 3), meta={"title": {"english": "Old"}, "mine": "stays", "num_favorites": 1}, saved=True)
    self.offer(1)
    self.assertEqual({"done": "filled"}, self.run_one("nhentai-1 - Old"))
    self.assertEqual({"title": {"english": "[Alpha] New 1", "pretty": "New"}, "mine": "stays", "num_favorites": 9, "manga_manager": meta_of(folder)["manga_manager"],
                      "id": 1, "upload_date": 5, "num_pages": 3, "tags": self.TAGS}, meta_of(folder))
    self.assertEqual({1: 1, 3: 2}, chapters(folder))
    before = folder.stat().st_mtime_ns
    self.assertEqual({"done": "same"}, self.run_one("nhentai-1 - Old"))
    self.assertEqual(before, folder.stat().st_mtime_ns)                     # the conversion does not have to look again
    self.offer(1, tags=[], title=None, num_favorites="many", upload_date=-1)
    self.assertEqual({"done": "same"}, self.run_one("nhentai-1 - Old"))     # what the site does not say is not deleted

  def test_merged(self):
    """No title and no likes: they belong to the first chapter only."""
    make_manga("Alpha", "Book Chapters 1-2", 2, meta={"id": 1, "ids": [1, 2]})
    make_manga("Alpha", "[Alpha] 3 Book Chapters 1-2", 2)
    for number in (1, 3):
      self.offer(number)
    for name, expected in (("Book Chapters 1-2", {"id": 1, "ids": [1, 2]}), ("[Alpha] 3 Book Chapters 1-2", {"id": 3})):
      self.assertEqual({"done": "filled"}, self.run_one(name))
      self.assertEqual({**expected, "upload_date": 5, "tags": self.TAGS}, meta_of(LIBRARY / "Alpha" / name))
    self.assertEqual(["1", "3"], self.galleries_asked())

  def test_only_this_one_failed(self):
    make_manga("Alpha", "nhentai-1", 1)
    make_manga("Alpha", "No number", 1)
    (make_manga("Alpha", "nhentai-5 - Broken", 1) / "meta.json").write_text("{", encoding="utf-8")
    for name, why in (("Nothing", "not there any more"), ("No number", "no gallery number"), ("nhentai-5 - Broken", "broken")):
      answer = self.run_one(name)
      self.assertEqual("failed", answer["done"])
      self.assertIn(why, answer["why"])
    self.assertEqual([], self.galleries_asked())
    self.offer(1)
    with saving_fails():
      self.assertEqual({"done": "failed", "why": "it could not be saved: the disk is full"}, self.run_one("nhentai-1"))
    self.assertEqual(["0001.png"], names(LIBRARY / "Alpha" / "nhentai-1"))
    self.fake.answers["/api/v2/galleries/1"] = (404, {})
    self.assertEqual({"done": "gone"}, self.run_one("nhentai-1"))
    self.assertEqual("connected", self.state()["state"])

  def test_site_problems(self):
    """The next manga would not work either, so these are errors."""
    make_manga("Alpha", "nhentai-1", 1)
    before, at = snapshot(), "/api/admin/info/run" + manga("Alpha", "nhentai-1")
    for body in ({}, [], {"id": 2, "tags": self.TAGS}, b"<html>"):
      self.fake.answers["/api/v2/galleries/1"] = (200, body)
      self.refused(502, at, {}, "The site has a problem with this manga")
    self.ok("/api/download/disconnect", {})
    self.refused(502, at, {}, "Press Connect on the Download page first")
    self.assertEqual(before, snapshot())

  def test_waits(self):
    """For another change, and for the searches of the user: these always have some questions left."""
    make_manga("Alpha", "nhentai-1", 1)
    self.offer(1)
    with self.server.jobs.change():
      self.assertIn("another change", self.run_one("nhentai-1")["why"])
    for number in range(search.PER_MINUTE - search.SPARE):
      self.search(f"name {number}")
    answer = self.run_one("nhentai-1")
    self.assertIn("searching", answer["why"])
    self.assertTrue(50 < answer["wait"] <= 61, answer)
    self.assertEqual([], self.galleries_asked())
    self.search("one more")

  def test_one_after_the_other(self):
    make_manga("Alpha", "nhentai-1", 1)
    self.offer(1)
    with mock.patch.object(search, "EVERY_SECONDS", 0.5):
      self.run_one("nhentai-1")
      started = time.monotonic()
      self.run_one("nhentai-1")
      self.assertGreater(time.monotonic() - started, 0.4)


class NewFromAuthorsTest(ConnectedTest):
  """New manga from my authors, one author after the other."""

  def setUp(self):
    super().setUp()
    patch = mock.patch.object(search, "EVERY_SECONDS", 0)
    patch.start()
    self.addCleanup(patch.stop)
    make_manga("Alpha", "Book", 1, meta={"id": 10, "ids": [10, 20], "tags": [{"id": 11, "type": "artist", "name": "alpha one"}]})
    make_manga("Alpha", "nhentai-15 - Old", 1)

  def plan(self):
    before = snapshot()
    plan = self.ok("/api/download/authors/plan", {})
    self.assertEqual((before, []), (snapshot(), self.asked()))
    return plan["authors"], plan["unknown"], plan["seconds"]

  def run_one(self, author="Alpha", **more):
    return self.ok("/api/download/authors/run", {"author": author, **more})

  def offer(self, *numbers, pages=1, **more):
    self.fake.answers["/api/v2/search"] = results(*(found(number, tag_ids=[11, 7], **more) for number in numbers), pages=pages)

  def test_plan(self):
    """Two artists on every manga of a folder are two searches. A folder without manga is left out."""
    make_manga("Both", "Book", 1, meta={"id": 1, "tags": [{"id": 1, "type": "artist", "name": "x"}, {"id": 2, "type": "artist", "name": "y"}]})
    make_manga("Nobody", "nhentai-1 - Book", 1)
    (LIBRARY / "Empty").mkdir()
    self.assertEqual((["Alpha", "Both"], ["Nobody"], 22), self.plan())

  def test_what_is_not_here(self):
    """Newer means newer than everything of this author that is here, also than the chapters of a merged manga."""
    make_manga("Beta", "nhentai-90 - Book", 1)
    make_zip(DOWNLOADS, "nhentai-40 - Waiting.zip")
    self.offer(90, 40, 30, 21, 20, 19, 15, 10, 9)
    answer = self.run_one(language="english", hide="bad tag, 5")
    self.assertEqual([(30, True), (21, True), (19, False), (9, False)], [(item["id"], item["newer"]) for item in answer["manga"]])
    self.assertEqual({"id": 30, "title": "Manga 30", "pages": 20, "favorites": 3, "language": None, "cover": True, "have": None, "author": "Alpha", "newer": True}, answer["manga"][0])
    self.assertEqual((0, False), (answer["hidden"], answer["more"]))
    self.assertEqual([{"query": 'artist:"alpha one" language:english -tag:"bad tag"', "sort": "date", "page": "1"}], self.asked())
    self.fake.answers["/api/v2/galleries/30"] = (200, {"id": 30, "pages": [{"thumbnail": "galleries/30/1t.webp"}]})
    self.assertEqual([True], self.ok("/api/download/preview", {"id": 30})["pages"])        # it is a found manga like every other

  def test_hidden(self):
    self.offer(31, 30, blacklisted=True)
    for more in ({"account": True}, {"hide": "7"}):
      answer = self.run_one(**more)
      self.assertEqual(([], 2), (self.ids(answer), answer["hidden"]))
    self.assertEqual([31, 30], self.ids(self.run_one()))

  def test_somebody_else(self):
    """The site also finds names that only begin the same."""
    self.fake.answers["/api/v2/search"] = results(found(31, tag_ids=[12]), found(30, tag_ids=[11]))
    self.assertEqual([30], self.ids(self.run_one()))

  def test_more_than_fit(self):
    for numbers, pages, more in (((40, 30), 2, True), ((40, 30), 1, False), ((40, 19), 2, False), ((), 2, False)):
      self.restart(KEY)
      self.connect()
      self.offer(*numbers, pages=pages)
      self.assertEqual(more, self.run_one()["more"], (numbers, pages))

  def test_two_artists(self):
    make_manga("Both", "Book", 1, meta={"id": 1, "tags": [{"id": 1, "type": "artist", "name": "x"}, {"id": 2, "type": "artist", "name": "y"}]})
    answers = [results(found(5, tag_ids=[1, 2]), found(4, tag_ids=[1])), results(found(6, tag_ids=[2]), found(5, tag_ids=[1, 2]))]
    self.fake.answers["/api/v2/search"] = answers
    self.assertEqual({4, 5, 6}, set(self.ids(self.run_one("Both"))))
    self.assertEqual(['artist:"x"', 'artist:"y"'], [one["query"] for one in self.asked()])

  def test_only_this_one_failed(self):
    self.assertIn("not in the library", self.run_one("Nobody")["failed"])
    self.assertEqual([], self.asked())
    for status in (403, 500):
      self.fake.answers["/api/v2/search"] = (status, {})
      self.assertIn("this search", self.run_one()["failed"])
    self.assertEqual("connected", self.state()["state"])

  def test_site_problems(self):
    """The next author would not work either, so these are errors."""
    at = "/api/download/authors/run"
    for data in ({}, {"author": 5}, {"author": ["Alpha"]}, {"author": "Alpha", "language": "x"}, {"author": "Alpha", "hide": 5}):
      self.refused(400, at, data, "Bad request.")
    self.fake.answers["/api/v2/search"] = (429, {})
    self.refused(502, at, {"author": "Alpha"}, "too many requests")
    self.refused(502, at, {"author": "Alpha"}, "too many requests")
    self.assertEqual(1, len(self.asked()))
    self.restart(KEY)
    self.refused(502, at, {"author": "Alpha"}, "Press Connect first")

  def test_leaves_some_for_the_user(self):
    for number in range(search.PER_MINUTE - search.SPARE):
      self.search(f"name {number}")
    wait = self.run_one()["wait"]
    self.assertTrue(50 < wait <= 61, wait)
    self.search("one more")
    self.assertEqual(search.PER_MINUTE - search.SPARE + 1, len(self.asked()))

  def test_one_after_the_other(self):
    """Also together with Fill in manga info. What is remembered does not wait."""
    self.offer(30)
    with mock.patch.object(search, "EVERY_SECONDS", 0.5):
      started = time.monotonic()
      self.run_one()
      self.run_one()
      self.assertLess(time.monotonic() - started, 0.4)
      self.refused(502, "/api/admin/info/run" + manga("Alpha", "Book"), {}, "a problem with this manga")
      self.assertGreater(time.monotonic() - started, 0.4)


class DownloadingTest(ConnectedTest):
  """Every manga has a zip on the server t9, at /<id>.zip"""

  def setUp(self):
    super().setUp()
    patch = mock.patch.object(downloads, "LINKS", 100)
    patch.start()
    self.addCleanup(patch.stop)
    self.fake.answers["/api/v2/search"] = results(*(found(number, english_title=f"(C9) [Circle (Some One)] Book {number}") for number in range(1, 10)))
    for number in range(1, 10):
      self.offer(number)
    self.search()
    self.addCleanup(lambda: [gate.set() for gate in self.fake.gates.values()])

  def offer(self, number, url=None, body=None, status=200, link=200):
    self.fake.answers[f"/api/v2/galleries/{number}/download"] = (link, {"url": url or f"https://t9.nhentai.net/{number}.zip?token=a%20b", "expires_at": 1})
    self.fake.answers[f"/{number}.zip"] = (status, self.zip(number) if body is None else body)

  def zip(self, number, **files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as file:
      file.writestr("1.png", picture(f"page of {number}"))
      file.writestr("meta.json", json.dumps({"id": number, "title": {"english": "x"}}))
      for name, content in files.items():
        file.writestr(name.replace("_", "."), content)
    return data.getvalue()

  def hold(self, *numbers):
    """These stop in the middle until their gate is opened."""
    for number in numbers:
      self.fake.gates[f"/{number}.zip"] = threading.Event()

  def open_gate(self, number):
    self.fake.gates[f"/{number}.zip"].set()

  def add(self, *ids):
    return self.ok("/api/download/add", {"ids": list(ids)})

  def states(self):
    return {job["id"]: job["state"] for job in self.ok("/api/download/list")["jobs"]}

  def until(self, **wanted):
    """Wait until the list is {id: state}, written as until(_1="saved")."""
    wanted = {int(number[1:]): state for number, state in wanted.items()}
    for _ in range(300):
      if self.states() == wanted:
        return self.ok("/api/download/list")
      time.sleep(0.02)
    self.assertEqual(wanted, self.states())

  def until_asked(self, *numbers):
    """Wait until the zips of these are on their way."""
    for _ in range(300):
      if all(job["done"] for job in self.ok("/api/download/list")["jobs"] if job["id"] in numbers):
        return
      time.sleep(0.02)
    self.fail("They did not start")

  def until_held(self, number):
    """Wait until the speed limit holds this one back."""
    for _ in range(300):
      if any(job["held"] for job in self.ok("/api/download/list")["jobs"] if job["id"] == number):
        return
      time.sleep(0.02)
    self.fail("It was not held back")

  def zips_asked(self):
    return [int(path[1:].split(".")[0]) for path, _ in self.fake.asked if ".zip" in path]

  def why(self, number):
    return next(job["why"] for job in self.ok("/api/download/list")["jobs"] if job["id"] == number)

  def unfinished(self):
    return [name for name in names(DOWNLOADS) if name.endswith(".unfinished")]

  def test_download(self):
    self.add(1, 2, 3)
    answer = self.until(_1="saved", _2="saved", _3="saved")
    self.assertEqual("", answer["pause"])
    self.assertEqual([f"nhentai-{number} - (C9) [Circle (Some One)] Book {number}.zip" for number in (1, 2, 3)], names(DOWNLOADS))
    self.assertEqual(self.fake.answers["/1.zip"][1], (DOWNLOADS / names(DOWNLOADS)[0]).read_bytes())
    self.assertEqual({("/1.zip?token=a%20b", None), ("/2.zip?token=a%20b", None), ("/3.zip?token=a%20b", None)},      # without the key
                     {(path, key) for path, key in self.fake.asked if ".zip" in path})
    self.assertEqual(["zip", "zip", "zip", None], [item["have"] for item in self.search()["manga"]][:4])
    self.assertEqual([["Circle", "Some One"]] * 3, [item["names"] for item in self.ok("/api/admin/downloads")["zips"]])
    self.add(1)                                                             # it is there already: nothing is asked
    self.assertEqual("It was already in the folder.", self.until(_2="saved", _3="saved", _1="saved")["jobs"][-1]["why"])
    self.assertEqual(3, len(self.zips_asked()))

  def test_two_at_a_time(self):
    self.hold(1, 2, 3, 4)
    self.add(1, 2, 3, 4)
    self.add(2, 4)                                                          # already in the list
    self.until_asked(1, 2)
    time.sleep(0.2)
    self.assertEqual({1: "running", 2: "running", 3: "waiting", 4: "waiting"}, self.states())
    self.open_gate(2)
    self.until(_1="running", _2="saved", _3="running", _4="waiting")
    for number in (1, 3, 4):
      self.open_gate(number)
    self.until(_1="saved", _2="saved", _3="saved", _4="saved")
    self.assertEqual([1, 2, 3, 4], sorted(self.zips_asked()))

  def test_not_too_fast(self):
    with mock.patch.object(downloads, "LINKS", 2):
      self.add(1, 2)
      self.until(_1="saved", _2="saved")
      self.add(3)
      self.until_held(3)
      held = self.ok("/api/download/list")["jobs"][-1]["held"]
      self.assertTrue(downloads.LINKS_SECONDS - 20 < held <= downloads.LINKS_SECONDS, held)       # shown as a countdown
      self.assertEqual(({1: "saved", 2: "saved", 3: "running"}, 2), (self.states(), len(self.zips_asked())))
      self.ok("/api/download/stop", {})                                     # it does not have to wait for the limit to stop
      self.until(_1="saved", _2="saved", _3="waiting")

  def test_goes_on_after_the_limit(self):
    """By itself. The time counts from the answer of the site, not from the question."""
    path = "/api/v2/galleries/1/download"
    with mock.patch.object(downloads, "LINKS", 1), mock.patch.object(downloads, "LINKS_SECONDS", 1):
      self.fake.gates[path] = threading.Event()                             # the site takes its time for the first link
      self.add(1)
      while not self.asked(path):                                           # so 1 is the first one for sure
        time.sleep(0.02)
      self.add(2)
      time.sleep(0.6)
      self.fake.gates[path].set()
      answered = time.monotonic()
      self.assertEqual([0, 0], [job["held"] for job in self.until(_1="saved", _2="saved")["jobs"]])
      self.assertGreater(time.monotonic() - answered, 0.9)
      self.assertEqual([1, 2], self.zips_asked())

  def test_stop_and_resume(self):
    self.hold(1, 2)
    self.add(1, 2, 3)
    self.until_asked(1, 2)
    self.assertEqual(2, len(self.unfinished()))
    started = time.monotonic()
    answer = self.ok("/api/download/stop", {})
    self.assertEqual(("stop", ["waiting"] * 3), (answer["pause"], [job["state"] for job in answer["jobs"]]))
    while self.unfinished() and time.monotonic() - started < 5:
      time.sleep(0.02)
    self.assertLess(time.monotonic() - started, 2)                          # at once, although the server sends nothing
    self.assertEqual([], names(DOWNLOADS))
    self.add(4)                                                             # still stopped
    time.sleep(0.1)
    self.assertEqual({1: "waiting", 2: "waiting", 3: "waiting", 4: "waiting"}, self.states())
    self.fake.gates.clear()
    self.ok("/api/download/resume", {})
    self.until(_1="saved", _2="saved", _3="saved", _4="saved")
    self.assertEqual(4, len(names(DOWNLOADS)))

  def test_too_many_requests(self):
    """The one that runs finishes, only the waiting ones pause. Also when the zip server says it."""
    for at in ("link", "zip"):
      self.hold(1)
      self.offer(2, **({"link": 429} if at == "link" else {"status": 429}))
      self.add(1)
      self.until_asked(1)                                                   # one that did not really start yet would pause too
      self.add(2, 3)
      answer = self.until(_1="running", _2="waiting", _3="waiting")
      self.assertEqual(("busy", "busy"), (answer["pause"], self.state()["state"]), at)
      self.refused(409, "/api/download/resume", {}, "too many requests")
      self.open_gate(1)
      self.until(_1="saved", _2="waiting", _3="waiting")
      self.assertEqual([1], [int(name.split()[0][8:]) for name in names(DOWNLOADS)])
      for file in DOWNLOADS.iterdir():
        file.unlink()
      self.offer(2)
      self.restart(KEY)
      self.connect()
      self.search()

  def test_broken_connection(self):
    self.hold(2)
    self.fake.cut.add("/1.zip")
    self.add(2)
    self.until_asked(2)                                                     # one that did not really start yet would pause too
    self.add(1, 3)
    answer = self.until(_1="failed", _2="running", _3="waiting")
    self.assertEqual(("dropped", "The connection broke."), (answer["pause"], self.why(1)))
    self.open_gate(2)
    self.until(_1="failed", _2="saved", _3="waiting")
    self.assertEqual(1, len(names(DOWNLOADS)))                              # what was there of 1 is deleted
    self.fake.cut.clear()
    self.ok("/api/download/resume", {})
    self.until(_1="failed", _2="saved", _3="saved")                         # 1 is not tried again by itself
    self.ok("/api/download/retry", {"id": 1})
    self.until(_2="saved", _3="saved", _1="saved")

  def test_clear(self):
    self.fake.cut.add("/1.zip")
    self.add(1)
    self.until(_1="failed")
    self.add(2)
    self.until(_1="failed", _2="saved")
    self.assertEqual({1: "failed"}, {job["id"]: job["state"] for job in self.ok("/api/download/clear", {"state": "saved"})["jobs"]})
    self.assertEqual([], self.ok("/api/download/clear", {"state": "failed"})["jobs"])
    self.assertEqual(1, len(names(DOWNLOADS)))                              # no file is touched
    self.refused(400, "/api/download/clear", {"state": "waiting"}, "Bad request.")

  def test_bad_zips(self):
    for number, (body, why) in enumerate((
        (b"<html>not a zip", "not a whole zip"), (self.zip(2)[:-30], "not a whole zip"), (self.zip(3, run_exe=b"MZ"), "run.exe"),
        (self.zip(4, **{"2_png": b"<script>"}), "not an image"), (self.zip(9), "meta.json is for gallery 9")), start=1):
      self.offer(number, body=body)
      self.add(number)
      self.until(**{f"_{n}": "failed" for n in range(1, number + 1)})
      self.assertIn(why, self.why(number))
    self.offer(6, status=404)
    self.offer(7, link=404)
    self.add(6, 7)
    self.until(**{f"_{n}": "failed" for n in range(1, 8)})
    self.assertEqual(("The zip server answered with error 404.", "The site does not have it any more."), (self.why(6), self.why(7)))
    self.assertEqual([], names(DOWNLOADS))

  def test_strange_links(self):
    """The key and the request only ever go to servers of the site, always encrypted."""
    for number, url in enumerate(("https://evil.example/1.zip", "http://t9.nhentai.net/1.zip", "https://t9.nhentai.net@evil.example/1.zip",
                                  "https://t9.nhentai.net:99/1.zip", "file:///C:/Windows/win.ini", "https://t9.nhentai.net/a\r\nX: y"), start=1):
      self.offer(number, url=url)
      self.add(number)
      self.until(**{f"_{n}": "failed" for n in range(1, number + 1)})
    self.assertIn("another server (https://evil.example)", self.why(1))
    self.assertEqual([], self.zips_asked())
    self.assertEqual({"nhentai.net"}, set(self.hosts))
    self.offer(7, status=302)                                               # a redirect is not followed
    self.add(7)
    self.until(**{f"_{n}": "failed" for n in range(1, 8)})
    self.assertIn("error 302", self.why(7))

  def test_names(self):
    for title, name in (("a/b\\c:d*?\"<>|\n e.", "nhentai-5 - abcd e.zip"), ("..\\..\\x", "nhentai-5 - x.zip"),
                        ("", "nhentai-5.zip"), ("x" * 500, f"nhentai-5 - {'x' * downloads.MAX_TITLE}.zip"), ("\u202egpj", "nhentai-5 - gpj.zip")):
      self.assertEqual(name, downloads.file_name(5, title), title)

  def test_only_found_manga(self):
    for ids in ([99], [1, 99]):
      self.refused(409, "/api/download/add", {"ids": ids}, "Search for them again")
    for ids in (None, [], ["1"], [True], "x"):
      self.refused(400, "/api/download/add", {"ids": ids}, "Select at least one manga.")
    self.refused(400, "/api/download/retry", {"id": "1"}, "Bad request.")
    self.ok("/api/download/retry", {"id": 1})
    self.assertEqual({}, self.states())

  def test_disconnect_and_close(self):
    self.hold(1)
    self.add(1, 2, 3)
    self.until_asked(1)
    self.ok("/api/download/disconnect", {})
    self.assertEqual("off", self.ok("/api/download/list")["pause"])
    self.assertNotIn("running", self.states().values())
    for path, data in (("resume", {}), ("add", {"ids": [4]}), ("retry", {"id": 1})):
      self.refused(409, "/api/download/" + path, data, "Press Connect first")
    self.connect()
    self.ok("/api/download/resume", {})
    self.until_asked(1)
    self.server.downloader.close()                                          # like the end of the program
    self.assertEqual([], self.unfinished())

  def test_left_behind(self):
    """After a crash only our own unfinished files are deleted at the next start."""
    mine = "nhentai-5-" + "0a" * 16 + ".unfinished"
    others = ["other.unfinished", "nhentai-5 - x.zip", "nhentai-5 - x.zip.crdownload", "nhentai-5-x.unfinished", "x" + mine]
    for name in [mine, *others]:
      (DOWNLOADS / name).write_bytes(b"x")
    (DOWNLOADS / ("nhentai-6-" + "0a" * 16 + ".unfinished")).mkdir()
    self.restart(KEY)
    self.assertEqual(sorted([*others, "nhentai-6-" + "0a" * 16 + ".unfinished"]), names(DOWNLOADS))

  def test_folder_problems(self):
    with mock.patch.object(self.server.downloader.downloads, "folder", DOWNLOADS / "away"):
      self.add(1)
      self.assertEqual("", self.until(_1="failed")["pause"])                # nothing waits, so there is nothing to pause
      self.assertIn("The folder does not exist", self.why(1))
    self.assertEqual([], names(DOWNLOADS))

  def test_editing_goes_on(self):
    """A download never blocks a change in the library."""
    make_manga("Alpha", "Book", 1)
    self.hold(1)
    self.add(1)
    self.until_asked(1)
    self.ok("/api/manga/delete" + manga("Alpha", "Book"), {})
    self.assertEqual({1: "running"}, self.states())


class TwoFoldersTest(WebTest):
  def setUp(self):
    super().setUp()
    self.other = DOWNLOADS / "second"
    self.other.mkdir()
    patch = mock.patch.object(config, "ZIP_FOLDERS", [DOWNLOADS, self.other])
    patch.start()
    self.addCleanup(patch.stop)
    make_manga("Alpha", "Book", 1)
    make_zip(DOWNLOADS, "nhentai-1 - [Alpha] a.zip")
    make_zip(DOWNLOADS, "nhentai-3 - [Alpha] both.zip")
    make_zip(self.other, "nhentai-2 - [Alpha] b.zip")
    make_zip(self.other, "nhentai-3 - [Alpha] both.zip", pages=5)

  def test_both_are_listed_and_moved(self):
    answer = self.ok("/api/admin/downloads")
    zips = [item["name"] for item in answer["zips"]]
    self.assertEqual((f"{DOWNLOADS} and {self.other}", 3), (answer["source"], len(zips)))
    self.ok("/api/admin/grab", {"moves": [{"zip": name, "author": "Alpha"} for name in zips]})
    self.assertEqual("Moved 3.", self.job()["summary"])
    self.assertEqual((["second"], ["nhentai-3 - [Alpha] both.zip"]), (names(DOWNLOADS), names(self.other)))      # the second one is never overwritten
    self.assertTrue(self.ok("/api/admin/downloads")["zips"][0]["clash"])

  def test_one_is_gone(self):
    config.ZIP_FOLDERS[1] = DOWNLOADS / "gone"
    answer = self.ok("/api/admin/downloads")
    self.assertEqual(2, len(answer["zips"]))
    self.assertIn("gone (cannot be read)", answer["source"])
