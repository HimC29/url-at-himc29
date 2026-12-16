"""Backend tests (stdlib unittest, no extra dependencies).

Run from the repo root:  python -m unittest discover -s tests -v
Everything runs against a throwaway SQLite DB in a temp directory; the
real data/links.db is never touched. Env vars must be set BEFORE importing
the app modules because config/db read them at import time.
"""

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TMP = tempfile.mkdtemp(prefix="urlshortener-tests-")
os.environ["DB_LOCATION"] = str(Path(_TMP) / "test.db")
os.environ["BASE_URL"] = "http://localhost:5000"
os.environ["RATE_LIMIT_MAX"] = "5"
os.environ["RATE_LIMIT_WINDOW_SECONDS"] = "3600"
os.environ.pop("TURNSTILE_SECRET_KEY", None)
os.environ.pop("TRUST_PROXY_HEADERS", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as app_module
from validation import parse_url

DB_PATH = os.environ["DB_LOCATION"]


def _clear_tables():
    conn = sqlite3.connect(DB_PATH)
    try:
        for table in ("links", "banned_domains", "rate_limits"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
    finally:
        conn.close()


class FakeTurnstileResponse:
    def __init__(self, success):
        self._body = json.dumps({"success": success}).encode()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


class ShortenerTests(unittest.TestCase):
    def setUp(self):
        _clear_tables()
        app_module.TURNSTILE_SECRET_KEY = ""
        self.client = app_module.app.test_client()

    def create(self, url="https://example.com/a-very-long-url", **kw):
        return self.client.post("/api/links", json={"url": url}, **kw)

    def test_privacy_page_serves_frontend(self):
        for path in ("/privacy", "/privacy/"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(b'id="root"', r.data)

    def test_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json(), {"status": "ok", "db": True})

    def test_create_redirect_and_preview(self):
        r = self.create()
        self.assertEqual(r.status_code, 201, r.get_json())
        code = r.get_json()["code"]
        self.assertEqual(len(code), 6)

        r = self.client.get("/" + code)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["Location"], "https://example.com/a-very-long-url")

        r = self.client.get("/" + code + "+")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Domain: example.com", r.get_data(as_text=True))

    def test_short_link_responses_carry_noindex_header(self):
        code = self.create().get_json()["code"]

        r = self.client.get("/" + code)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["Location"], "https://example.com/a-very-long-url")
        self.assertEqual(r.headers.get("X-Robots-Tag"), "noindex")

        r = self.client.get("/" + code + "+")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Robots-Tag"), "noindex")

        for path in ("/Ab3Xy9", "/Ab3Xy9+"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 404, path)
            self.assertEqual(r.headers.get("X-Robots-Tag"), "noindex", path)

        # The homepage itself stays indexable: no noindex header.
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIsNone(r.headers.get("X-Robots-Tag"))

    def test_create_invalid_url_http_400(self):
        r = self.create("not-a-url")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["error"], "bad_request")

    def test_validation_rejects(self):
        cases = [
            ("", "empty"),
            ("example.com", "no scheme"),
            ("ftp://example.com/x", "ftp scheme"),
            ("http://127.0.0.1/x", "raw ip"),
            ("http://2130706433/x", "integer ip"),
            ("http://0x7f000001/x", "hex ip"),
            ("http://0177.0.0.1/x", "octal ip"),
            ("https://example.com:99999/x", "bad port"),
            ("https://example.com:0/x", "port 0"),
            ("https://user:pass@example.com/x", "embedded credentials"),
            ("https://xn--nxasmq6b.example/x", "punycode host"),
            ("https://example.com/f.exe", "risky extension"),
            ("https://example.com/f.EXE?x=1", "uppercase risky extension"),
            ("http://localhost:5000/Ab3Xy9", "points back at this shortener"),
        ]
        for url, label in cases:
            with self.subTest(label=label):
                _, error = parse_url({"url": url})
                self.assertIsNotNone(error, url)

    def test_validation_accepts_normal_url(self):
        url, error = parse_url({"url": "https://sub.example.co.uk/path?q=1"})
        self.assertIsNone(error)
        self.assertEqual(url, "https://sub.example.co.uk/path?q=1")

    def test_banned_domain_including_subdomains(self):
        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO banned_domains VALUES ('bad.example')")
        conn.commit()
        conn.close()
        r = self.create("https://deep.sub.bad.example/x")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["message"], "Url domain is banned.")

    def test_unknown_code_json_and_html(self):
        r = self.client.get("/Ab3Xy9", headers={"Accept": "application/json"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.get_json()["error"], "not_found")

        r = self.client.get("/Ab3Xy9", headers={"Accept": "text/html"})
        self.assertEqual(r.status_code, 404)
        self.assertIn("Link not found", r.get_data(as_text=True))
        self.assertIn('href="/"', r.get_data(as_text=True))

    def test_expired_code_410_and_purged_on_next_create(self):
        code = self.create().get_json()["code"]
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "UPDATE links SET expires_at = '2000-01-01T00:00:00+00:00' WHERE code = ?",
            (code,),
        )
        conn.commit()
        conn.close()

        r = self.client.get("/" + code, headers={"Accept": "application/json"})
        self.assertEqual(r.status_code, 410)

        r = self.client.get("/" + code, headers={"Accept": "text/html"})
        self.assertEqual(r.status_code, 410)
        self.assertIn("Link expired", r.get_data(as_text=True))

        # Creating a new link purges expired rows: the old code becomes 404.
        self.assertEqual(self.create("https://example.org/").status_code, 201)
        r = self.client.get("/" + code, headers={"Accept": "application/json"})
        self.assertEqual(r.status_code, 404)

    def test_rate_limit_returns_429_with_retry_after(self):
        for i in range(5):
            r = self.create(f"https://example.com/{i}")
            self.assertEqual(r.status_code, 201, r.get_json())
        r = self.create("https://example.com/one-too-many")
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.get_json()["error"], "rate_limited")
        self.assertTrue(r.headers.get("Retry-After"))

    def test_spoofed_forwarded_for_ignored_by_default(self):
        for i in range(5):
            r = self.client.post(
                "/api/links",
                json={"url": f"https://example.com/{i}"},
                headers={"X-Forwarded-For": f"10.0.0.{i}"},
            )
            self.assertEqual(r.status_code, 201, r.get_json())
        r = self.client.post(
            "/api/links",
            json={"url": "https://example.com/spoof"},
            headers={"X-Forwarded-For": "10.9.9.9"},
        )
        self.assertEqual(r.status_code, 429)

    def test_turnstile_required_only_when_configured(self):
        # Not configured: tokenless creation works (covered elsewhere too).
        self.assertEqual(self.create().status_code, 201)

        app_module.TURNSTILE_SECRET_KEY = "test-secret"
        r = self.create("https://example.org/no-token")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.get_json()["error"], "captcha_failed")

        with mock.patch.object(
            app_module,
            "urlopen",
            return_value=FakeTurnstileResponse(False),
        ):
            r = self.client.post(
                "/api/links",
                json={"url": "https://example.org/bad", "turnstileToken": "tok"},
            )
            self.assertEqual(r.status_code, 403)

        with mock.patch.object(
            app_module,
            "urlopen",
            return_value=FakeTurnstileResponse(True),
        ):
            r = self.client.post(
                "/api/links",
                json={"url": "https://example.org/good", "turnstileToken": "tok"},
            )
            self.assertEqual(r.status_code, 201, r.get_json())


if __name__ == "__main__":
    unittest.main()
