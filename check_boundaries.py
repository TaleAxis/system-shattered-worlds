"""Verify build-tool imports and the actual player archive independently of the builder."""

import ast
import hashlib
import json
import stat
import sys
import zipfile
from pathlib import Path


def check_imports(source: str, allowed_local: tuple[str, ...] = ()) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module:
                raise ValueError(f"relative import on line {node.lineno}")
            names = [node.module]
        else:
            continue
        for name in names:
            if name.partition(".")[0] not in sys.stdlib_module_names and name not in allowed_local:
                raise ValueError(f"non-stdlib import {name} on line {node.lineno}")


def check_archive(path: Path, manifest: bytes) -> None:
    with zipfile.ZipFile(path) as archive:
        if archive.namelist() != ["system.json"]:
            raise ValueError("archive must contain exactly one root system.json")
        entry = archive.getinfo("system.json")
        mode = entry.external_attr >> 16
        if not stat.S_ISREG(mode) or mode & 0o111:
            raise ValueError("system.json must be a non-executable regular file")
        if entry.date_time != (1980, 1, 1, 0, 0, 0):
            raise ValueError("system.json must use the fixed ZIP timestamp")
        if entry.compress_type != zipfile.ZIP_STORED:
            raise ValueError("store system.json without compression")
        if entry.file_size != len(manifest) or archive.read(entry) != manifest:
            raise ValueError("packaged data differs from the validated source")


def main() -> None:
    root = Path(__file__).resolve().parent
    for path in root.glob("*.py"):
        allowed = ("check_boundaries", "package_system") if path.name.startswith("test_") else ()
        try:
            check_imports(path.read_text(encoding="utf-8"), allowed)
        except ValueError as error:
            raise SystemExit(f"{path.name}: {error}") from error
    manifest = (root / "system.json").read_bytes()
    revision = json.loads(manifest)["revision"]
    path = root / "dist" / f"shattered-worlds-r{revision}.zip"
    check_archive(path, manifest)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if path.with_suffix(".zip.sha256").read_bytes() != f"{digest}  {path.name}\n".encode():
        raise SystemExit("unexpected archive checksum")
    print(f"Standard-library imports, contents and checksum of {path.name} OK")


if __name__ == "__main__":
    main()
