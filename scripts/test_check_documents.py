"""Exercise PDF memory accounting without launching a viewer."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import check_documents


class DocumentWorkers(unittest.TestCase):
    def test_incomplete_process_rows_cannot_hide_an_over_budget_renderer(self):
        app = SimpleNamespace(pid=42)
        walk = check_documents.Documents()
        baseline = b"  100  /usr/bin/other\n"
        loaded = (b"  100  \n"
                  b"  200  /System/Library/WebKit.WebContent\n")
        with patch.object(check_documents.os, "name", "posix"), \
                patch.object(check_documents, "footprint", side_effect={42: 50, 100: 1, 200: 300}.__getitem__), \
                patch.object(check_documents.subprocess, "check_output", side_effect=[baseline, loaded]):
            walk.observe(app, "PDF baseline\n")
            walk.observe(app, "PDF loaded\n")
        self.assertIn("PDF page 300.0 MiB\n", walk.log)
        self.assertIn("FAIL large memory\n", walk.log)
