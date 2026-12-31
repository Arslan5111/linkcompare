import contextlib
import http.server
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import linkcompare as lc


class Handler(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(204 if self.path == "/" else 403)
        self.end_headers()

    def log_message(self, *_):
        pass


class Tests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(lc.normalize_target("example.com"), "https://example.com/")
        for url in ("ftp://a", "https://x/?secret=a", "https://user:pass@x", "https://x/#a"):
            with self.assertRaises(ValueError):
                lc.normalize_target(url)

    def test_local_probe_and_cli(self):
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with tempfile.TemporaryDirectory() as root:
                    out1, out2 = Path(root) / "first.json", Path(root) / "second.json"
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        for label, out in (("wifi", out1), ("mobile", out2)):
                            args = ["probe", "--label", label, "--target", base,
                                    "--target", base+"/blocked", "--samples", "1", "--out", str(out)]
                            self.assertEqual(lc.main(args), 0)
                    report = lc.read_report(out1)
                    self.assertEqual(report["summary"][base+"/"]["http_2xx_3xx_pct"], 100)
                    self.assertEqual(report["summary"][base+"/blocked"]["http_response_pct"], 100)
                    self.assertEqual(report["summary"][base+"/blocked"]["http_2xx_3xx_pct"], 0)
                    capture = io.StringIO()
                    with contextlib.redirect_stdout(capture):
                        self.assertEqual(lc.main(["compare", str(out1), str(out2)]), 0)
                    self.assertIn("wifi → mobile", capture.getvalue())
                    self.assertIn("HTTP 2xx/3xx", capture.getvalue())
            finally:
                server.shutdown()
                thread.join()

    def test_dns_failure(self):
        with patch("linkcompare.socket.getaddrinfo", side_effect=OSError("bad DNS")):
            row = lc.probe("https://example.com/", 1)
        self.assertEqual(row["error_stage"], "dns")
        self.assertIsNone(row["http_status"])
        s = lc.summarize([row], ["https://example.com/"])["https://example.com/"]
        self.assertEqual(s["errors"]["dns"], 1)
        self.assertEqual(s["http_response_pct"], 0)
        self.assertIsNone(s["median_response_ms"])

    def test_percentile(self):
        self.assertEqual(lc.percentile([1, 2, 3, 4], .95), 4)
        self.assertIsNone(lc.percentile([], .95))

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "test.json"
            out.write_text("KEEP")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(lc.main(["probe", "--label", "x", "--out", str(out)]), 2)
            self.assertEqual(out.read_text(), "KEEP")


if __name__ == "__main__":
    unittest.main()
