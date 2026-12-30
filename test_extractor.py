"""Offline tests with tiny synthetic notebooks."""
import base64
import gzip
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPT = Path(__file__).with_name("xopp-image-extractor.py")
extract = runpy.run_path(str(SCRIPT))["extract_images_from_xopp"]
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)
GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


def notebook(*images):
    body = b"".join(b"<image>" + base64.encodebytes(data) + b"</image>" for data in images)
    return b"<xournal><page><layer>" + body + b"</layer></page></xournal>"


class Extractor(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "my notes.xopp"
        self.out = self.root / "saved images"
        self.source.write_bytes(notebook(PNG, GIF))

    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], cwd=self.root,
                              capture_output=True, text=True, timeout=10)

    def test_usage_names_the_script_and_returns_failure(self):
        result = self.cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(SCRIPT.name, result.stderr)

    def test_non_ascii_destination_on_a_legacy_output_stream(self):
        dest = self.out / "笔记"
        probe = """
import runpy, sys
sys.stdout.reconfigure(encoding="cp1252")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""
        result = subprocess.run([sys.executable, "-I", "-c", probe, SCRIPT, self.source, dest],
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((dest / "image_001.png").read_bytes(), PNG)

    def test_both_input_formats_preserve_order_and_bytes(self):
        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                body = notebook(PNG, JPEG, GIF, PNG)
                self.source.write_bytes(gzip.compress(body) if compressed else body)
                dest = self.out / str(compressed)
                result = self.cli(self.source, dest)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual({p.name: p.read_bytes() for p in dest.iterdir()}, {
                    "image_001.png": PNG, "image_002.jpg": JPEG,
                    "image_003.gif": GIF, "image_004.png": PNG,
                })

    def test_previous_pages_are_released_during_extraction(self):
        # Keep the memory measurement separate from the test runner and the fixture.
        page = b"<page><layer><stroke>" + b"10.00 20.00 " * 1000 + b"</stroke></layer></page>"
        with gzip.open(self.source, "wb") as stream:
            stream.write(b"<xournal>")
            for _ in range(400):
                stream.write(page)
            stream.write(notebook(PNG).split(b"<xournal>")[1])
        probe = """
import runpy, sys, tracemalloc
extract = runpy.run_path(sys.argv[1])["extract_images_from_xopp"]
tracemalloc.start()
extract(sys.argv[2], sys.argv[3])
print(tracemalloc.get_traced_memory()[1])
"""
        result = subprocess.run([sys.executable, "-I", "-c", probe, SCRIPT, self.source, self.out],
                                check=True, capture_output=True, text=True, timeout=10)
        self.assertLess(int(result.stdout.splitlines()[-1]), len(page) * 200)
        self.assertEqual((self.out / "image_001.png").read_bytes(), PNG)

    def test_corrupt_tail_rolls_back_the_first_page(self):
        body = notebook(PNG).replace(b"</xournal>", b" " * 70000 + b"</xournal>")
        for i, broken in enumerate((body[:-5], gzip.compress(body)[:-3])):
            with self.subTest(i=i):
                self.source.write_bytes(broken)
                dest = self.out / str(i)
                result = self.cli(self.source, dest)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(list(dest.glob("*")), [])

    def test_bad_notebook_reports_failure_without_creating_outputs(self):
        compressed = gzip.compress(notebook(PNG))
        cases = [b"<xournal>", compressed[:-5], compressed[:-8] + b"\x00" * 8,
                 b'<?xml version="1.0" encoding="wrong-encoding"?><xournal/>', None]
        for i, body in enumerate(cases):
            with self.subTest(i=i):
                if body:
                    self.source.write_bytes(body)
                else:
                    self.source.unlink()
                dest = self.out / str(i)
                result = self.cli(self.source, dest)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(dest.exists())

    def test_plain_and_gzipped_xml_use_the_declared_encoding(self):
        body = ('<?xml version="1.0" encoding="UTF-16"?>' + notebook(PNG).decode("ascii")).encode("utf-16")
        for compressed in (False, True):
            with self.subTest(compressed=compressed):
                self.source.write_bytes(gzip.compress(body) if compressed else body)
                dest = self.out / str(compressed)
                result = self.cli(self.source, dest)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((dest / "image_001.png").read_bytes(), PNG)

    def test_foreign_xml_cannot_export_images(self):
        self.source.write_bytes(notebook(PNG).replace(b"xournal", b"unrelated"))
        result = self.cli(self.source, self.out)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.out.exists())

    def test_preview_alone_counts_as_zero_images(self):
        self.source.write_bytes(b"<xournal><preview>" + base64.b64encode(PNG) + b"</preview></xournal>")
        result = self.cli(self.source, self.out)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0 image", result.stdout)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_bad_image_never_becomes_a_fake_png(self):
        cases = (b"", b" \n", b"!!!!!", b"not-base64", b"?" + base64.b64encode(PNG),
                 base64.b64encode(b"plain text"), base64.b64encode(b"GIF8"))
        for i, content in enumerate(cases):
            with self.subTest(content=content[:12]):
                self.source.write_bytes(notebook(PNG, b"").replace(b"<image></image>",
                                                                   b"<image>" + content + b"</image>"))
                dest = self.out / str(i)
                with self.assertRaisesRegex(ValueError, "image 2"):
                    extract(self.source, dest)
                self.assertEqual(list(dest.glob("*")), [])

    def test_late_collision_leaves_the_whole_directory_untouched(self):
        self.out.mkdir()
        old = self.out / "image_002.gif"
        old.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            extract(self.source, self.out)
        self.assertEqual(old.read_bytes(), b"keep")
        self.assertEqual(list(self.out.iterdir()), [old])

    def test_failed_second_write_removes_only_new_outputs(self):
        self.out.mkdir()
        other = self.out / "unrelated"
        other.write_bytes(b"keep")
        failed = self.out / "image_002.gif"
        original_open = open

        def fail_second(path, mode="r", *args, **kwargs):
            if Path(path) == failed and mode in ("wb", "xb"):
                raise OSError("disk full")
            return original_open(path, mode, *args, **kwargs)

        with patch("builtins.open", fail_second), self.assertRaises(OSError):
            extract(self.source, self.out)
        self.assertEqual(list(self.out.iterdir()), [other])
        self.assertEqual(other.read_bytes(), b"keep")

    def test_output_link_does_not_overwrite_the_notebook(self):
        self.out.mkdir()
        try:
            (self.out / "image_001.png").symlink_to(self.source)
        except OSError as exc:
            self.skipTest(str(exc))
        original = self.source.read_bytes()
        with self.assertRaises(FileExistsError):
            extract(self.source, self.out)
        self.assertEqual(self.source.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
