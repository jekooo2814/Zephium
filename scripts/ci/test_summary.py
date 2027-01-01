import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class TestSummary(unittest.TestCase):
    def test_final_failures_are_separate_from_recovered_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "junit.xml"
            summary = Path(directory) / "summary.md"
            report.write_text("""<testsuites><testsuite>
                <testcase classname="shell" name="ok"/>
                <testcase classname="shell" name="broken"><failure/><rerunFailure/></testcase>
                <testcase classname="shell" name="timeout"><error/></testcase>
                <testcase classname="shell" name="recovered"><flakyFailure/></testcase>
            </testsuite></testsuites>""", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, Path(__file__).with_name("flaky-summary.py"), report],
                env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
                check=True, capture_output=True, text=True,
            )
            self.assertEqual(result.stdout.count("::warning"), 1)
            self.assertIn("shell recovered", result.stdout)
            self.assertEqual(summary.read_text(encoding="utf-8"), (
                "### Failed tests\n\n- `shell broken`\n- `shell timeout`\n\n"
                "### Tests that passed only on a retry\n\n- `shell recovered`\n"
            ))
