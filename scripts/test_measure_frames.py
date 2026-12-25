"""Exercise the frame protocol with a console process instead of a native window."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch


class FrameMeasurement(unittest.TestCase):
    def exercise(self, status):
        program = """
import sys
print("MEASURE ready", flush=True)
for line in sys.stdin:
    if line.strip() == "quit":
        sys.exit(int(sys.argv[1]))
    print("MEASURE", line.strip(), flush=True)
"""
        start = subprocess.Popen

        def launch(command, **kwargs):
            if command[0] == "fixture-shell":
                command = [sys.executable, "-c", program, str(status)]
            return start(command, **kwargs)

        script = Path(__file__).with_name("measure-frames.py")
        with patch.object(sys, "path", sys.path.copy()), \
                patch.object(sys, "argv", [str(script), "fixture-shell"]), \
                patch.object(subprocess, "Popen", launch), \
                patch("http.server.ThreadingHTTPServer"), redirect_stdout(StringIO()):
            runpy.run_path(str(script))

    def test_failed_shutdown_after_all_frame_samples_fails_the_run(self):
        self.exercise(0)
        with self.assertRaisesRegex(RuntimeError, "exit 7"):
            self.exercise(7)
