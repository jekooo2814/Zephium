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
    def replay(self, hits, misses):
        replies = ("ready", "empty", "opaque", "draws 0", "draws 1", "side-drag",
                   "sidebar", "canvas", "normal", "renderers []", "pair 2", "renderers []",
                   "scale", "input", "single", "side-drag", "panel", "split", "split-drag",
                   "closed", "renderers []")
        app = Mock(stdin=StringIO(), stdout=StringIO("".join(f"MEASURE {r}\n" for r in replies)))
        app.wait.return_value = 0
        server = SimpleNamespace(server_port=1234, lock=threading.Lock(),
                                 count=Counter(hit=hits, miss=misses))
        with patch.dict(run.__globals__, WINDOWS=False, gpu=Mock()), \
                patch.dict(run.__globals__["PERF"], usage=lambda _: (0, 0)), \
                patch("subprocess.Popen", return_value=app), patch("time.sleep"), \
                patch("sys.stdout", new=StringIO()):
            run(Path("."), server)

    def test_exactly_one_trusted_hit(self):
        self.replay(1, 0)
        for hits, misses in ((0, 1), (2, 0), (1, 1)):
            with self.subTest(hits=hits, misses=misses), self.assertRaisesRegex(RuntimeError, "scaled click"):
                self.replay(hits, misses)
