import json
import unittest
from unittest import mock

from loopdose import LoopDose


class FakeResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode()

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.ld = LoopDose(base_url="https://example.test/")

    def _call(self, fn):
        with mock.patch("urllib.request.urlopen", return_value=FakeResponse({"ok": True})) as m:
            result = fn()
        return result, m.call_args[0][0].full_url

    def test_search_builds_query(self):
        result, url = self._call(lambda: self.ld.search("OCR", category="documents", limit=5))
        self.assertEqual(result, {"ok": True})
        self.assertEqual(url, "https://example.test/api/capabilities?q=OCR&category=documents&limit=5")

    def test_get_quotes_id(self):
        _, url = self._call(lambda: self.ld.get("mistral ocr"))
        self.assertEqual(url, "https://example.test/api/capabilities/mistral%20ocr")

    def test_compare_repeats_id(self):
        _, url = self._call(lambda: self.ld.compare("a", "b"))
        self.assertEqual(url, "https://example.test/api/capabilities/compare?id=a&id=b")

    def test_compare_rejects_one_id(self):
        with self.assertRaises(ValueError):
            self.ld.compare("a")

    def test_search_rejects_bad_category(self):
        with self.assertRaises(ValueError):
            self.ld.search(category="music")

    def test_search_rejects_bad_limit(self):
        with self.assertRaises(ValueError):
            self.ld.search(limit=500)


if __name__ == "__main__":
    unittest.main()
