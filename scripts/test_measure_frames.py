"""Exercise the frame protocol with a console process instead of a native window."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import os
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch


class FrameMeasurement(unittest.TestCase):
    def exercise(self, status, pages="2", marker=""):
        program = """
import os, sys
if os.getenv("ZEPHIUM_MEASURE_PAIR") == "warm":
    print("MEASURE restore", flush=True)
    sys.exit(2)
print("MEASURE ready", flush=True)
for line in sys.stdin:
    if line.strip() == "quit":
        if sys.argv[3].startswith("shutdown "):
            print("MEASURE", sys.argv[3].removeprefix("shutdown "), flush=True)
        if sys.argv[3] != "silent":
            print("MEASURE failed" if sys.argv[3] == "late" else "MEASURE clean", flush=True)
        sys.exit(int(sys.argv[1]))
    if line.strip() in ("pan", "zoom"):
        if line.strip() == "pan" and sys.argv[3] == "panel":
            print("MEASURE panel 12", flush=True)
        sample = "steps 34 drawn 32 on-time 30 late 2 missed 1 draw 3 5 8"
        if sys.argv[3].startswith("times "):
            sample = sample.split(" draw ")[0] + " draw " + sys.argv[3][6:]
        if sys.argv[3] == line.strip():
            sample = "" if line.strip() == "pan" else sample[:-2]
        print("MEASURE", line.strip(), sample, flush=True)
        continue
    if line.strip() == "pair" and sys.argv[3] and not sys.argv[3].startswith("shutdown "):
        print("MEASURE", sys.argv[3], flush=True)
    print("MEASURE pair " + sys.argv[2] if line.strip() == "pair" else "MEASURE " + line.strip(), flush=True)
"""
        start = subprocess.Popen

        def launch(command, **kwargs):
            if command[-3:] == ["fixture-shell", "--temporary", "--measure"]:
                command = [sys.executable, "-c", program, str(status), pages, marker]
            return start(command, **kwargs)

        script = Path(__file__).with_name("measure-frames.py")
        with patch.object(sys, "path", sys.path.copy()), \
                patch.object(sys, "argv", [str(script), "fixture-shell"]), \
                patch.object(subprocess, "Popen", launch), \
                patch("http.server.ThreadingHTTPServer") as server, redirect_stdout(StringIO()) as output:
            self.addCleanup(server.return_value.__exit__.assert_called_once)
            self.addCleanup(server.return_value.__enter__.return_value.shutdown.assert_called_once_with)
            runpy.run_path(str(script))
            return output.getvalue()

    def test_launch_uses_the_platform_wrapper(self):
        command = ["fixture-guard", "fixture-shell", "--temporary", "--measure"]
        with patch("start_app.command", return_value=command) as wrapper:
            self.exercise(0)
            wrapper.assert_called_once_with("fixture-shell", "--temporary", "--measure")

    def test_frame_run_does_not_enter_warm_profile_handshake(self):
        with patch.dict(os.environ, {"ZEPHIUM_MEASURE_PAIR": "warm"}):
            self.exercise(0)

    def test_panel_stats_cannot_satisfy_a_pan_request(self):
        output = self.exercise(0, marker="panel")
        self.assertIn("cards 1 MEASURE pan steps 34", output)
        self.assertIn("pair 3 MEASURE pan steps 34", output)

    def test_failed_shutdown_after_all_frame_samples_fails_the_run(self):
        self.exercise(0)
        with self.assertRaisesRegex(RuntimeError, "exit 7"):
            self.exercise(7)

    def test_zero_exit_requires_a_clean_shutdown(self):
        for marker in ("silent", "late", "shutdown unknown", "shutdown slow page"):
            with self.subTest(marker=marker), self.assertRaisesRegex(RuntimeError, "shutdown"):
                self.exercise(0, marker=marker)

    def test_incomplete_motion_cannot_pass_with_a_clean_exit(self):
        for step in ("pan", "zoom"):
            with self.subTest(step=step), self.assertRaisesRegex(RuntimeError, step):
                self.exercise(0, marker=step)

    def test_pair_requires_two_presented_pages(self):
        for count in ("0", "1", "20"):
            with self.subTest(count=count), self.assertRaisesRegex(RuntimeError, "two live pages"):
                self.exercise(0, count)

    def test_failure_markers_are_not_hidden_by_later_samples(self):
        for marker in ("failed", "unknown", "slow page"):
            with self.subTest(marker=marker), self.assertRaisesRegex(RuntimeError, marker):
                self.exercise(0, marker=marker)

    def test_draw_percentiles_are_ordered(self):
        self.exercise(0, marker="times 5 5 5")
        for times in ("7 5 8", "3 9 8"):
            with self.subTest(times=times), self.assertRaisesRegex(RuntimeError, "pan"):
                self.exercise(0, marker="times " + times)
