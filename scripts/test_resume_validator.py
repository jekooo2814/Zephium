from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import threading
import unittest

from qualification.file_workflows import FixtureHandler, RESUME_BYTES


class ResumeValidator(unittest.TestCase):
    def test_resume_only_with_current_validator(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler) as server:
            server.token = "sample"
            server.resume_lock = threading.Lock()
            server.resume_interrupted = False
            worker = threading.Thread(target=server.serve_forever, args=(0.01,))
            worker.start()
            try:
                with closing(HTTPConnection(*server.server_address, timeout=5)) as conn:
                    conn.request("GET", "/sample/resumable", headers={"Range": f"bytes={len(RESUME_BYTES)}-"})
                    with conn.getresponse() as response:
                        self.assertEqual(response.status, 416)
                        self.assertEqual(response.getheader("Content-Range"), f"bytes */{len(RESUME_BYTES)}")
                for tag, status in [('"older"', 200), ('"zephium-resume-v1"', 206), (None, 206)]:
                    headers = {"Range": "bytes=65536-"}
                    if tag:
                        headers["If-Range"] = tag
                    with closing(HTTPConnection(*server.server_address, timeout=5)) as conn:
                        conn.request("GET", "/sample/resumable", headers=headers)
                        with conn.getresponse() as response:
                            self.assertEqual(response.status, status)
                            self.assertEqual(response.read(), RESUME_BYTES[65536:] if status == 206 else RESUME_BYTES)
            finally:
                server.shutdown()
                worker.join()
