import json
import re
import unittest
from pathlib import Path

from blearn import result_link

VECTOR_FILE = (
    Path(__file__).resolve().parents[2] / "contract" / "result-link.vector.json"
)


class ResultLinkTests(unittest.TestCase):
    def setUp(self):
        self.vector = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))

    def test_encode_matches_contract_vector(self):
        self.assertEqual(
            result_link.encode_result(self.vector["payload"]), self.vector["fragment"]
        )

    def test_fragment_has_no_padding_or_url_unsafe_chars(self):
        # Different lengths cover every padding case. The accents and the ~ and ?
        # runs give the bytes that plain base64 turns into + and /.
        for lesson in ("a", "ab", "abc", "é~~~???", "ÿ~?~?"):
            with self.subTest(lesson):
                fragment = result_link.encode_result(
                    {**self.vector["payload"], "lesson": lesson}
                )
                self.assertRegex(fragment, re.compile(r"\Av1\.[A-Za-z0-9_-]+\Z"))

    def test_make_payload_counts_and_order(self):
        results = [{"ok": ok} for ok in (True, True, True, False, True, True)]
        payload = result_link.make_payload(
            {"id": "2-03-extrude"}, results, "0.1.0", "5.3.1", 1766563200
        )
        self.assertEqual(payload, self.vector["payload"])
        self.assertEqual(list(payload), list(self.vector["payload"]))

    def test_result_url_strips_trailing_slash(self):
        expected = f"http://x/r#{self.vector['fragment']}"
        for site in ("http://x/", "http://x"):
            with self.subTest(site):
                self.assertEqual(
                    result_link.result_url(site, self.vector["payload"]), expected
                )
