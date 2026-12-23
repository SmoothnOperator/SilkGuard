import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import run_server  # noqa: E402


class TestSilkGuardServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = run_server.ReusableTCPServer(("127.0.0.1", 0), run_server.Handler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def _assert_security_headers(self, headers):
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertEqual(
            headers.get("Content-Security-Policy"),
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
        )
        self.assertEqual(
            headers.get("Permissions-Policy"),
            "camera=(self), microphone=(), geolocation=(), payment=()",
        )

    def test_health_endpoint(self):
        with urllib.request.urlopen(f"{self.base_url}/health") as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("application/json", resp.headers.get("Content-Type", ""))
            self.assertEqual(resp.headers.get("Cache-Control"), "no-cache")
            self._assert_security_headers(resp.headers)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["status"], "ok")
            self.assertIsInstance(data["uptimeSeconds"], (int, float))
            self.assertGreaterEqual(data["uptimeSeconds"], 0)

    def test_index_html_served_with_no_cache_and_security_headers(self):
        with urllib.request.urlopen(f"{self.base_url}/index.html") as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Cache-Control"), "no-cache")
            self._assert_security_headers(resp.headers)
            body = resp.read().decode("utf-8")
            self.assertIn("SilkGuard", body)
            self.assertIn(
                '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\' \'unsafe-inline\'; style-src \'self\' \'unsafe-inline\' https://fonts.googleapis.com; font-src \'self\' https://fonts.gstatic.com; img-src \'self\' data: blob:; media-src \'self\' blob:; connect-src \'self\'; object-src \'none\'; base-uri \'self\'; form-action \'self\'">',
                body,
            )
            self.assertNotIn("frame-ancestors", body)

    def test_static_assets_cached_public_max_age(self):
        for asset in ("/css/styles.css", "/js/app.js", "/favicon.svg"):
            with self.subTest(asset=asset):
                with urllib.request.urlopen(f"{self.base_url}{asset}") as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Cache-Control"), "public, max-age=3600")
                    self._assert_security_headers(resp.headers)

    def test_json_data_served_with_no_cache(self):
        with urllib.request.urlopen(f"{self.base_url}/data/model_benchmark_metrics.json") as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Cache-Control"), "no-cache")
            self._assert_security_headers(resp.headers)

    def test_directory_listing_forbidden_returns_403(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base_url}/css/")
        err = ctx.exception
        try:
            self.assertEqual(err.code, 403)
            self._assert_security_headers(err.headers)
        finally:
            err.close()


if __name__ == "__main__":
    unittest.main()
