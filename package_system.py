"""Validate a TaleAxis v1 manifest and package the Shattered Worlds data."""

import hashlib
import json
import re
import zipfile
from pathlib import Path

MANIFEST = Path(__file__).with_name("system.json")
FIELDS = {"formatVersion", "id", "name", "revision", "roundSeconds"}


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def parse_manifest(raw: bytes) -> dict:
    """Match the v1 object accepted by taleaxis_system::System::from_json."""
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    if not isinstance(data, dict) or data.keys() != FIELDS:
        raise ValueError(f"expected exactly {sorted(FIELDS)}")
    for field, maximum in (
        ("formatVersion", 1),
        ("revision", 2**32 - 1),
        ("roundSeconds", 2**64 - 1),
    ):
        value = data[field]
        # JSON booleans are Python int subclasses but are never valid counts.
        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError(f"{field} must be an integer from 1 to {maximum}")
    system_id = data["id"]
    if not isinstance(system_id, str) or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", system_id):
        raise ValueError("invalid system id")
    name = data["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("missing system name")
    name.encode("utf-8")  # Reject unpaired Unicode surrogates in JSON escapes.
    return data


def build(raw: bytes, directory: Path) -> Path:
    data = parse_manifest(raw)
    if data["id"] != "shattered-worlds" or data["roundSeconds"] != 12:
        raise ValueError("expected shattered-worlds with a 12-second round")
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / f"shattered-worlds-r{data['revision']}.zip"
    # A single allowlisted file, fixed metadata, no dependence on the host compressor.
    entry = zipfile.ZipInfo("system.json", date_time=(1980, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    with zipfile.ZipFile(archive, "w") as package:
        package.writestr(entry, raw, compress_type=zipfile.ZIP_STORED)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_bytes(f"{digest}  {archive.name}\n".encode())
    return archive


if __name__ == "__main__":
    print(build(MANIFEST.read_bytes(), MANIFEST.parent / "dist"))
