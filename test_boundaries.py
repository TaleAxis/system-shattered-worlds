import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_boundaries import check_archive, check_imports
from package_system import MANIFEST, build


class BoundaryTests(unittest.TestCase):
    def test_stdlib_even_inside_functions(self):
        check_imports("import sys, ast as parser\nfrom pathlib import Path")
        for source in (
            "import json, requests",
            "from client.ui import widget",
            "from . import helper",
            "def build():\n    import third_party",
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                check_imports(source)

    def test_only_original_regular_json_file_is_shipped(self):
        raw = MANIFEST.read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            archive = build(raw, Path(temp))
            check_archive(archive, raw)
            for name, data, mode in (
                ("script.py", b"print(1)", stat.S_IFREG | 0o644),
                ("../system.json", raw, stat.S_IFREG | 0o644),
                ("system.json", raw, stat.S_IFREG | 0o755),
                ("system.json", raw, stat.S_IFLNK | 0o644),
                ("system.json", b'{"script":"run()"}', stat.S_IFREG | 0o644),
            ):
                with self.subTest(name=name, mode=mode):
                    entry = zipfile.ZipInfo(name)
                    entry.external_attr = mode << 16
                    with zipfile.ZipFile(archive, "w") as package:
                        package.writestr(entry, data)
                    with self.assertRaises(ValueError):
                        check_archive(archive, raw)

    def test_archive_with_extra_script_fails(self):
        raw = MANIFEST.read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            archive = build(raw, Path(temp))
            with zipfile.ZipFile(archive, "a") as package:
                package.writestr("plugin.js", "run()")
            with self.assertRaises(ValueError):
                check_archive(archive, raw)
