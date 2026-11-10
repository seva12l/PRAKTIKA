"""Run against the latest WatchList app: python3 tests/watchlist_smoke.py [base URL]."""

import html
import http.cookiejar
import re
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE_URL = (sys.argv.pop(1) if len(sys.argv) > 1 else "http://127.0.0.1:3000").rstrip("/")


class WatchlistSmokeTest(unittest.TestCase):
    def setUp(self):
        self.client = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def request(self, path, data=None):
        body = None if data is None else urllib.parse.urlencode(data).encode()
        try:
            response = self.client.open(BASE_URL + path, body, timeout=15)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, html.unescape(response.read().decode())

    def post(self, path, token_page, **fields):
        status, page = self.request(token_page)
        self.assertEqual(status, 200)
        token = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', page)
        self.assertIsNotNone(token)
        fields["__RequestVerificationToken"] = html.unescape(token.group(1))
        return self.request(path, fields)

    def test_safe_watchlist_actions(self):
        title = "UX-smoke-" + uuid.uuid4().hex
        status, page = self.post(
            "/Watchlist/Add", "/Watchlist/Add",
            Title=title, Genre="Drama", Type="Movie", Status="Planned",
        )
        self.assertEqual(status, 200)
        match = re.search(re.escape(title) + r'.*?href="/Watchlist/Details/(\d+)"', page, re.S)
        self.assertIsNotNone(match)
        item_id = match.group(1)
        details = f"/Watchlist/Details/{item_id}"
        delete = f"/Watchlist/Delete/{item_id}"
        watched = f"/Watchlist/MarkAsWatched/{item_id}"
        try:
            for source in ("/", details):
                status, page = self.request(source)
                self.assertEqual(status, 200)
                self.assertRegex(page, rf'<form(?=[^>]*action="{watched}")(?=[^>]*method="post")[^>]*>')
            self.assertEqual(self.request(watched)[0], 405)
            self.assertEqual(self.request(watched, {})[0], 400)
            self.assertEqual(self.request(delete, {})[0], 400)
            self.assertIn("Запланировано", self.request(details)[1])

            status, page = self.request(delete)
            self.assertEqual(status, 200)
            self.assertIn(title, page)
            self.assertIn("Это действие нельзя отменить", page)
            self.assertRegex(page, r'<a[^>]*href="/"[^>]*>Отмена</a>')
            self.assertIn(title, self.request("/")[1])
            self.assertEqual(self.request(details)[0], 200)

            self.assertEqual(self.post(watched, details)[0], 200)
            self.assertIn("Просмотрено", self.request(details)[1])
            self.assertEqual(self.post(delete, delete)[0], 200)
            self.assertEqual(self.request(details)[0], 404)
            self.assertEqual(self.request(delete)[0], 404)
        finally:
            if self.request(details)[0] == 200:
                self.post(delete, delete)


if __name__ == "__main__":
    unittest.main()
