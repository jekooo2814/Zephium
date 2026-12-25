"""Exercise malformed snapshot fixtures without loading a live results page."""
from pathlib import Path
import runpy
import tempfile
import unittest

from playwright.sync_api import sync_playwright


replay = runpy.run_path(str(Path(__file__).with_name("test-answers-snapshot.py")))["replay"]


class AnswerSamples(unittest.TestCase):
    def test_repeated_ids_cannot_hide_an_earlier_sample(self):
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
            root = Path(tmp)
            sample = '<template id="clock">last</template>'
            for html, expected in (
                (sample * 2, '{"clock":"value"}'),
                (sample, '{"clock":"first","clock":"last"}'),
            ):
                (root / "sample.html").write_text(html, encoding="utf-8")
                (root / "sample.json").write_text(expected, encoding="utf-8")
                with self.subTest(html=html), self.assertRaisesRegex(
                    AssertionError, "sample.html: duplicate answer sample: clock"
                ):
                    replay(playwright.chromium, root)
