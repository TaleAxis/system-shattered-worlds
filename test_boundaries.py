import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

from check_boundaries import check_archive, check_imports
from package_system import MANIFEST, build


class BoundaryTests(unittest.TestCase):
    def test_stdlib_even_inside_functions(self) -> None:
        check_imports("import sys, ast as parser\nfrom pathlib import Path")
        for source in (
            "import json, requests",
            "from client.ui import widget",
            "from . import helper",
            "def build():\n    import third_party",
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                check_imports(source)

    def test_only_original_regular_json_file_is_shipped(self) -> None:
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

    def test_archive_with_extra_script_fails(self) -> None:
        raw = MANIFEST.read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            archive = build(raw, Path(temp))
            with zipfile.ZipFile(archive, "a") as package:
                package.writestr("plugin.js", "run()")
            with self.assertRaises(ValueError):
                check_archive(archive, raw)

    def test_archive_rejects_variable_timestamps_and_compression(self) -> None:
        raw = MANIFEST.read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "example.zip"
            for year, compression in ((2026, zipfile.ZIP_STORED), (1980, zipfile.ZIP_DEFLATED)):
                with self.subTest(year=year, compression=compression):
                    entry = zipfile.ZipInfo("system.json", date_time=(year, 1, 1, 0, 0, 0))
                    entry.external_attr = (stat.S_IFREG | 0o644) << 16
                    with zipfile.ZipFile(archive, "w") as package:
                        package.writestr(entry, raw, compress_type=compression)
                    with self.assertRaisesRegex(ValueError, "timestamp|compression"):
                        check_archive(archive, raw)
