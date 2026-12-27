import unittest

from qualification.file_workflows import FILES, verify_upload


class UploadForm(unittest.TestCase):
    def test_matching_file_still_requires_a_complete_form(self):
        body = (b'--sample\r\nContent-Disposition: form-data; name="file"; filename="sample.txt"\r\n\r\n'
                + FILES["zephium-upload.txt"] + b"\r\n")
        form = "multipart/form-data; boundary=sample"
        complete = body + b"--sample--\r\n"
        self.assertTrue(verify_upload(form, complete)["ok"])
        with self.assertRaises(ValueError):
            verify_upload(form, body)
        with self.assertRaises(ValueError):
            verify_upload("multipart/mixed; boundary=sample", complete)

    def test_unselected_controls_must_not_hide_extra_file_bytes(self):
        form = "multipart/form-data; boundary=sample"
        first = (b'--sample\r\nContent-Disposition: form-data; name="single"; filename="sample.txt"\r\n\r\n'
                 + FILES["zephium-upload.txt"] + b"\r\n")
        empty = b'--sample\r\nContent-Disposition: form-data; name="folder"; filename=""\r\n\r\n'
        end = b"\r\n--sample--\r\n"
        self.assertTrue(verify_upload(form, first + empty + end)["ok"])
        with self.assertRaises(ValueError):
            verify_upload(form, first + empty + b"unexpected" + end)
