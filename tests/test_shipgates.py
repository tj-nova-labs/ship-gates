"""Good-site / bad-site fixtures for every check, including a live leak probe against a local
server that answers 200 to every path (the case where naive status-code probes report false "clean")."""
import functools
import http.server
import os
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shipgates import checks as C  # noqa: E402
from shipgates.cli import main  # noqa: E402


def png(w, h, noise=False):
    raw = b"".join(b"\x00" + (os.urandom(w * 3) if noise else b"\x20\x40\x80" * w) for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


GOOD_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="g"><stop offset="0"/>'
            '<stop offset="1"/></linearGradient></defs><g><circle cx="32" cy="32" r="30" fill="url(#g)"/>'
            '<path d="M10 40 L32 8 L54 40Z"/><path d="M20 44h24v6H20z"/><ellipse cx="32" cy="52" rx="8" ry="2"/></g></svg>')
BAD_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="#36f"/><text x="12" y="44">AB</text></svg>'


def make_site(good):
    d = tempfile.mkdtemp(prefix="site-")
    open(os.path.join(d, "favicon.ico"), "wb").write(b"\x00\x00\x01\x00" + b"\x00" * 100)
    open(os.path.join(d, "favicon.svg"), "w").write(GOOD_SVG if good else BAD_SVG)
    open(os.path.join(d, "apple-touch-icon.png"), "wb").write(png(180, 180, noise=True) if good else png(57, 57))
    head = ('<link rel="icon" href="/favicon.svg"><link rel="apple-touch-icon" href="/apple-touch-icon.png">'
            '<meta property="og:image" content="https://example.com/og.png">') if good else ''
    body = '<a href="/about">About</a><img src="img/logo.png">' if good else '<a href="/missing">x</a><a href="#">Buy</a><button>Go</button>'
    open(os.path.join(d, "index.html"), "w").write("<html><head>%s</head><body>%s</body></html>" % (head, body))
    os.makedirs(os.path.join(d, "about"))
    open(os.path.join(d, "about", "index.html"), "w").write("<p>about</p>")
    os.makedirs(os.path.join(d, "img"))
    open(os.path.join(d, "img", "logo.png"), "wb").write(png(4, 4))
    if not good:
        open(os.path.join(d, ".env"), "w").write("API_TOKEN=not-a-real-token\n")
        open(os.path.join(d, "deploy.sh"), "w").write("#!/bin/sh\necho deploy\n")
        open(os.path.join(d, "notes.bak"), "w").write("plain words that look like nothing special\n")
    return d


class SPAHandler(http.server.SimpleHTTPRequestHandler):
    """Answers 200 with index.html for anything that does not exist, like many SPA hosts."""
    def send_head(self):
        path = self.translate_path(self.path)
        if not os.path.exists(path):
            self.path = "/index.html"
        return super().send_head()

    def log_message(self, *a):
        pass


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.good, cls.bad = make_site(True), make_site(False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.good)
        shutil.rmtree(cls.bad)

    def test_favicon(self):
        self.assertEqual(C.favicon_dir(self.good).failed, 0)
        self.assertGreaterEqual(C.favicon_dir(self.bad).failed, 2)  # no declarations, 57px touch icon

    def test_icon_quality(self):
        self.assertEqual(C.icon_quality(self.good).failed, 0)
        r = C.icon_quality(self.bad)
        self.assertTrue(any("contains <text>" in m for k, m in r.items if k == "fail"))

    def test_links(self):
        self.assertEqual(C.links(self.good).failed, 0)
        self.assertEqual(C.links(self.bad).failed, 1)

    def test_leaks_local(self):
        self.assertEqual(C.leaks_local(self.good).failed, 0)
        self.assertEqual(C.leaks_local(self.bad).failed, 3)

    def test_dead_buttons(self):
        self.assertEqual(len([1 for k, _ in C.dead_buttons(self.bad).items if k == "warn"]), 2)
        self.assertFalse([1 for k, _ in C.dead_buttons(self.good).items if k == "warn"])

    def test_robots(self):
        bad = "User-agent: *\nDisallow: /admin\nDisallow: /api/\n\nUser-agent: GPTBot\nAllow: /\nDisallow: /admin\n"
        r = C.robots(bad)
        fails = " ".join(m for k, m in r.items if k == "fail")
        self.assertIn("missing 1", fails)          # GPTBot lacks /api/
        self.assertIn("starts with `Allow: /`", fails)
        self.assertIn("GPTBot -> /admin", fails)    # proven with a first-match parser
        good = C.robots_template(["/admin", "/api/"])
        self.assertEqual(C.robots(good).failed, 0)
        nt = C.robots_template(["/admin"], policy="no-training")
        self.assertIn("User-agent: CCBot\nDisallow: /", nt)

    def test_leaks_live_against_catch_all_server(self):
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(SPAHandler, directory=self.bad))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = "http://127.0.0.1:%d" % srv.server_port
            r = C.leaks_live(url, root=self.bad)
            fails = " ".join(m for k, m in r.items if k == "fail")
            self.assertIn("/.env", fails)
            self.assertIn("/deploy.sh", fails)
            self.assertIn("LEAK /notes.bak", fails)  # only the md5 comparison can catch this one
            self.assertTrue(any("positive control" in m for k, m in r.items if k == "ok"))
            self.assertNotIn("/backup.sql", fails)   # absent files answer like the calibrated baseline
        finally:
            srv.shutdown()
            srv.server_close()

    def test_cli_exit_codes(self):
        self.assertEqual(main(["check", self.good]), 0)
        self.assertEqual(main(["check", self.bad]), 1)
        self.assertEqual(main(["check", self.good, "--strict-icon"]), 0)
        self.assertEqual(main(["icon", self.bad]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
