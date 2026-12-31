"""Replay the measurement protocol without a native window."""
from collections import Counter
from io import StringIO
from pathlib import Path
import runpy
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


run = runpy.run_path(str(Path(__file__).with_name("measure-engine.py")))["run"]


class ScaledClick(unittest.TestCase):
    def replay(self, hits, misses, shutdown=("clean",), delay=0, startup_delay=0):
        replies = ("interactive", "ready", "empty", "opaque", "draws 0", "draws 1", "side-drag",
                   "sidebar", "canvas", "normal", "renderers []", "pair 2", "renderers []",
                   "scale", "input", "single", "side-drag", "panel", "split", "split-drag",
                   "closed", "renderers []") + shutdown
        app = Mock(stdin=StringIO(), stdout=StringIO("".join(f"MEASURE {r}\n" for r in replies)))
        app.wait.return_value = 0
        self.addCleanup(self.assert_pipe_closed, app.stdin)
        self.addCleanup(self.assert_pipe_closed, app.stdout)
        server = SimpleNamespace(server_port=1234, lock=threading.Lock(),
                                 count=Counter(hit=hits, miss=misses))
        elapsed = 0

        def clock():
            nonlocal elapsed
            if not app.stdin.getvalue():
                elapsed += startup_delay
            elif app.stdin.getvalue().endswith("input\n"):
                elapsed += 0.5
            elif app.stdin.getvalue().endswith("quit\n"):
                elapsed += delay
            return elapsed

        with patch("time.monotonic", clock), patch.dict(run.__globals__, WINDOWS=False, gpu=Mock()), \
                patch.dict(run.__globals__["PERF"], usage=lambda _: (0, 0)), \
                patch("subprocess.Popen", return_value=app), patch("time.sleep"), \
                patch("sys.stdout", new=StringIO()):
            run(Path("."), server)

    def assert_pipe_closed(self, pipe):
        self.assertTrue(pipe.closed)

    def test_exactly_one_trusted_hit(self):
        self.replay(1, 0)
        for hits, misses in ((0, 0), (0, 1), (2, 0), (1, 1)):
            with self.subTest(hits=hits, misses=misses), self.assertRaisesRegex(RuntimeError, "scaled click"):
                self.replay(hits, misses)

    def test_zero_exit_cannot_hide_missing_or_failed_shutdown(self):
        for shutdown in ((), ("failed", "clean"), ("clean", "failed"), ("unknown", "clean"),
                         ("slow close", "clean")):
            with self.subTest(shutdown=shutdown), self.assertRaisesRegex(RuntimeError, "shutdown"):
                self.replay(1, 0, shutdown)

    def test_shutdown_drains_more_than_one_queue_of_events(self):
        self.replay(1, 0, ("draws 0",) * 100 + ("clean",))

    def test_shutdown_deadline_applies_even_with_queued_output(self):
        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            self.replay(1, 0, ("draws 0",) * 20 + ("clean",), delay=1)

    def test_queued_events_cannot_extend_the_startup_deadline(self):
        with self.assertRaisesRegex(RuntimeError, "No response during startup"):
            self.replay(1, 0, startup_delay=12)

    def test_failure_with_full_queue_releases_output_reader(self):
        started = []
        thread = threading.Thread

        def track(*args, **kwargs):
            worker = thread(*args, **kwargs)
            started.append(worker)
            return worker

        with patch("threading.Thread", track), patch("threading.excepthook") as error:
            with self.assertRaisesRegex(RuntimeError, "shutdown"):
                self.replay(1, 0, ("failed",) + ("draws 0",) * 200)
            for worker in started:
                worker.join(timeout=1)
                self.assertFalse(worker.is_alive(), worker.name)
            error.assert_not_called()
