from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import unittest


report = runpy.run_path(str(Path(__file__).with_name("measure-saves.py")))["report"]


class SaveReport(unittest.TestCase):
    def setUp(self):
        self.lines = [
            f"MEASURE save {kind} {n * 1000000} {(n - 3) * 1000000} 1000000 1000000 1000000"
            for kind in ("note", "move", "tick") for n in range(4, 24)
        ]
        self.lines.append("MEASURE saves 40 315125000")

    def test_middle_and_slowest_keep_the_actual_slowest_split(self):
        # A faster edit can have the longest commit.
        self.lines[1] = "MEASURE save note 5000000 0 0 5000000 0"
        out = StringIO()
        with redirect_stdout(out):
            report("\n".join(self.lines + ["MEASURE clean"]))
        rows = [line.split() for line in out.getvalue().splitlines()]
        self.assertIn(["note", "median", "13.500", "10.500", "1.000", "1.000", "1.000"], rows)
        self.assertIn(["note", "slowest", "23.000", "20.000", "1.000", "1.000", "1.000"], rows)
        self.assertIn("40 notes at once took 315.125 ms", out.getvalue())

    def test_complete_timings_still_require_clean_shutdown(self):
        out = StringIO()
        with redirect_stdout(out), self.assertRaisesRegex(ValueError, "shutdown"):
            report("\n".join(self.lines))
        self.assertEqual(out.getvalue(), "")

    def test_invalid_nanoseconds_fail_before_printing_a_partial_report(self):
        for value in ("1_000", "9" * 400):
            for index, line in ((0, f"MEASURE save note {value} {value} 0 0 0"),
                                (-1, f"MEASURE saves 40 {value}")):
                rows = self.lines.copy()
                rows[index] = line
                out = StringIO()
                with self.subTest(index=index, value=value), redirect_stdout(out):
                    with self.assertRaises(ValueError):
                        report("\n".join(rows + ["MEASURE clean"]))
                    self.assertEqual(out.getvalue(), "")

    def test_missing_extra_failed_and_inconsistent_receipts_fail_the_run(self):
        for rows in (self.lines[1:], self.lines[:-1], self.lines + [self.lines[0]],
                     self.lines + ["MEASURE failed"], self.lines + [self.lines[-1]],
                     ["MEASURE save note 10 1 1 1 1"] + self.lines[1:]):
            with self.assertRaises(ValueError):
                report("\n".join(rows + ["MEASURE clean"]))


if __name__ == "__main__":
    unittest.main()
