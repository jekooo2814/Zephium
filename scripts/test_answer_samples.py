"""Exercise malformed snapshot fixtures without loading a live results page."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock


replay = runpy.run_path(str(Path(__file__).with_name("test-answers-snapshot.py")))["replay"]


class AnswerSamples(unittest.TestCase):
    def test_repeated_ids_cannot_hide_an_earlier_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.html").write_text("", encoding="utf-8")
            engine = Mock()
            engine.name = "test"
            page = engine.launch.return_value.new_page.return_value
            for pairs, expected in (
                ([["clock", "first"], ["clock", "last"]], '{"clock":"last"}'),
                ([["clock", "last"]], '{"clock":"first","clock":"last"}'),
            ):
                page.evaluate.return_value = pairs
                (root / "sample.json").write_text(expected, encoding="utf-8")
                with self.subTest(expected=expected), self.assertRaisesRegex(
                    AssertionError, "sample.html: duplicate answer sample: clock"
                ):
                    replay(engine, root)

    def test_empty_or_unpaired_fixtures_fail_before_launch(self):
        for files in ([], ["sample.json"], ["sample.html"]):
            with self.subTest(files=files), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                for name in files:
                    (root / name).write_text("{}", encoding="utf-8")
                engine = Mock()
                with self.assertRaisesRegex(AssertionError, "answer fixtures"):
                    replay(engine, root)
                engine.launch.assert_not_called()

    def test_empty_snapshots_and_missing_null_samples_cannot_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.html").write_text("", encoding="utf-8")
            engine = Mock()
            engine.name = "test"
            page = engine.launch.return_value.new_page.return_value
            for expected in ("{}", '{"clock":null}', "[]"):
                with self.subTest(expected=expected):
                    page.evaluate.return_value = []
                    (root / "sample.json").write_text(expected, encoding="utf-8")
                    with self.assertRaisesRegex(AssertionError, "sample.html"):
                        replay(engine, root)

    def test_blank_sample_ids_report_the_missing_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.html").write_text("", encoding="utf-8")
            (root / "sample.json").write_text('{"clock":"ok"}', encoding="utf-8")
            engine = Mock()
            engine.name = "test"
            page = engine.launch.return_value.new_page.return_value
            for name in ("", "  "):
                page.evaluate.return_value = [["clock", "ok"], [name, "ignored"]]
                with self.subTest(name=name), self.assertRaisesRegex(
                    AssertionError, "sample.html: missing answer sample id"
                ):
                    replay(engine, root)
