import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from package_system import MANIFEST, build, parse_manifest


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = MANIFEST.read_bytes()
        self.data = json.loads(self.raw)

    def test_published_system(self) -> None:
        self.assertEqual(
            parse_manifest(self.raw),
            {
                "formatVersion": 1,
                "id": "shattered-worlds",
                "name": "Осколки миров",
                "revision": 1,
                "roundSeconds": 12,
            },
        )

    def test_all_fields_are_required(self) -> None:
        for key in self.data:
            draft = self.data.copy()
            del draft[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                parse_manifest(json.dumps(draft).encode())

    def test_loader_rejects_invalid_values_and_unknown_fields(self) -> None:
        cases = {
            "formatVersion": [True, 1.0, 0, 2, "1"],
            "id": ["", "-x", "x-", "x--y", "X", "x_y", "я", "../x", "x\n", None],
            "name": [None, " ", "\u2003", "\ud800", 5],
            "revision": [False, 1.0, -1, 0, 2**32, "1"],
            "roundSeconds": [True, -1, 0, 1.5, 2**64, None, "12"],
            "script": ["run()"],
            "layout": [{}],
        }
        for key, values in cases.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    parse_manifest(json.dumps({**self.data, key: value}).encode())

    def test_loader_rejects_invalid_json_shape_encoding_and_duplicate_keys(self) -> None:
        for raw in (
            b"null",
            b'{"oops":',
            b"\xff",
            self.raw + b"{}",
            json.dumps(list(self.data.values())).encode(),
            b'{"revision": 1,' + self.raw[1:],
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                parse_manifest(raw)

    def test_loader_accepts_other_systems_and_integer_limits(self) -> None:
        draft = dict(self.data, id="example-2", revision=2**32 - 1, roundSeconds=2**64 - 1)
        self.assertEqual(parse_manifest(json.dumps(draft).encode()), draft)

    def test_package_refuses_another_system_or_wrong_duration(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            for draft in (dict(self.data, id="other"), dict(self.data, roundSeconds=6)):
                with self.subTest(draft=draft), self.assertRaises(ValueError):
                    build(json.dumps(draft).encode(), Path(folder))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_reproducible_data_only_package_and_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            (directory / "script.py").touch()
            archive = build(self.raw, directory)
            self.assertEqual(archive.name, "shattered-worlds-r1.zip")
            first = archive.read_bytes()
            self.assertEqual(first, build(self.raw, directory).read_bytes())
            with zipfile.ZipFile(archive) as package:
                self.assertEqual(package.namelist(), ["system.json"])
                self.assertEqual(package.read("system.json"), self.raw)
                self.assertEqual(package.getinfo("system.json").date_time, (1980, 1, 1, 0, 0, 0))
            self.assertEqual(
                (directory / (archive.name + ".sha256")).read_bytes(),
                f"{hashlib.sha256(first).hexdigest()}  {archive.name}\n".encode(),
            )
