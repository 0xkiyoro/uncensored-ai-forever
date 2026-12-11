import hashlib
import http.server
import os
import tempfile
import threading
import unittest
import urllib.request

from ark import fetch

DATA = bytes(range(256)) * 4096 + b"tail"  # about 1 MB, not a multiple of the chunk size
SHA = hashlib.sha256(DATA).hexdigest()
GIT = hashlib.sha1(b"blob %d\0" % len(DATA) + DATA).hexdigest()


class Handler(http.server.BaseHTTPRequestHandler):
    ranges = True          # honour Range requests
    cut_after = None       # close the connection after this many bytes, once
    seen = []              # (path, Range header, Authorization header)

    def log_message(self, *a):
        pass

    def do_GET(self):
        cls = type(self)
        cls.seen.append((self.path, self.headers.get("Range"), self.headers.get("Authorization")))
        if self.path.startswith("/redirect"):
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:%d/file" % self.server.server_address[1])
            self.end_headers()
            return
        if self.path == "/missing":
            self.send_error(404)
            return
        start = 0
        rng = self.headers.get("Range")
        if rng and cls.ranges:
            start = int(rng.split("=")[1].rstrip("-"))
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(DATA) - 1, len(DATA)))
        else:
            self.send_response(200)
        body = DATA[start:]
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if cls.cut_after is not None:
            n, cls.cut_after = cls.cut_after, None
            self.wfile.write(body[:n])
            self.wfile.flush()
            self.connection.close()
            return
        self.wfile.write(body)


class Fetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.port = cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        Handler.ranges, Handler.cut_after, Handler.seen = True, None, []
        self.dir = tempfile.TemporaryDirectory()
        self.dest = os.path.join(self.dir.name, "sub", "model.gguf")
        self.url = "http://127.0.0.1:%d/file" % self.port

    def tearDown(self):
        self.dir.cleanup()

    def read(self):
        with open(self.dest, "rb") as f:
            return f.read()

    def test_downloads_and_verifies(self):
        n = fetch.download(self.url, self.dest, len(DATA), sha256=SHA)
        self.assertEqual(n, len(DATA))
        self.assertEqual(self.read(), DATA)
        self.assertFalse(os.path.exists(self.dest + ".part"))

    def test_git_checksum_for_small_files(self):
        fetch.download(self.url, self.dest, len(DATA), git_sha1=GIT)
        self.assertEqual(self.read(), DATA)

    def test_resumes_a_part_file_with_a_range_request(self):
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA[:300000])
        n = fetch.download(self.url, self.dest, len(DATA), sha256=SHA)
        self.assertEqual(n, len(DATA) - 300000)
        self.assertEqual(Handler.seen[-1][1], "bytes=300000-")
        self.assertEqual(self.read(), DATA)

    def test_restarts_when_the_server_ignores_ranges(self):
        Handler.ranges = False
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(DATA[:300000])
        fetch.download(self.url, self.dest, len(DATA), sha256=SHA)
        self.assertEqual(self.read(), DATA)

    def test_continues_after_a_dropped_connection(self):
        Handler.cut_after = 200000
        fetch.download(self.url, self.dest, len(DATA), sha256=SHA, retries=3)
        self.assertEqual(self.read(), DATA)
        self.assertGreaterEqual(len(Handler.seen), 2)
        self.assertTrue(Handler.seen[-1][1].startswith("bytes="))

    def test_a_wrong_checksum_deletes_the_file(self):
        with self.assertRaises(fetch.ChecksumError):
            fetch.download(self.url, self.dest, len(DATA), sha256="0" * 64)
        self.assertFalse(os.path.exists(self.dest))
        self.assertFalse(os.path.exists(self.dest + ".part"))

    def test_a_damaged_part_file_is_caught(self):
        os.makedirs(os.path.dirname(self.dest))
        with open(self.dest + ".part", "wb") as f:
            f.write(b"x" * 300000)
        with self.assertRaises(fetch.ChecksumError):
            fetch.download(self.url, self.dest, len(DATA), sha256=SHA)
        fetch.download(self.url, self.dest, len(DATA), sha256=SHA)  # the next run starts clean
        self.assertEqual(self.read(), DATA)

    def test_a_missing_file_fails_at_once(self):
        with self.assertRaises(urllib.error.HTTPError):
            fetch.download("http://127.0.0.1:%d/missing" % self.port, self.dest, len(DATA), sha256=SHA, retries=3)
        self.assertEqual(len(Handler.seen), 1)

    def test_progress_reaches_the_total(self):
        marks = []
        fetch.download(self.url, self.dest, len(DATA), sha256=SHA, progress=lambda d, t: marks.append((d, t)))
        self.assertEqual(marks[-1], (len(DATA), len(DATA)))

    def test_the_token_goes_to_hugging_face_only(self):
        self.assertEqual(fetch._token_for("https://huggingface.co/a/b/resolve/x/f", "T"), "T")
        self.assertIsNone(fetch._token_for("https://github.com/a/b/releases/download/v1/f", "T"))
        self.assertIsNone(fetch._token_for("https://huggingface.co.evil.example/f", "T"))
        fetch.download(self.url, self.dest, len(DATA), sha256=SHA, token="T")
        self.assertIsNone(Handler.seen[-1][2])

    def test_a_redirect_to_another_host_drops_the_authorization_header(self):
        opener = urllib.request.build_opener(fetch._DropAuthOnOtherHost)
        req = urllib.request.Request("http://localhost:%d/redirect" % self.port, headers={"Authorization": "Bearer T", "Range": "bytes=10-"})
        with opener.open(req, timeout=10) as r:
            self.assertEqual(r.status, 206)
        first, second = Handler.seen[-2], Handler.seen[-1]
        self.assertEqual(first[2], "Bearer T")
        self.assertIsNone(second[2])
        self.assertEqual(second[1], "bytes=10-")

    def test_hash_file_rejects_a_wrong_size(self):
        fetch.download(self.url, self.dest, len(DATA), sha256=SHA)
        self.assertTrue(fetch.hash_file(self.dest, len(DATA), sha256=SHA))
        self.assertFalse(fetch.hash_file(self.dest, len(DATA) - 1, sha256=SHA))


if __name__ == "__main__":
    unittest.main()
