"""Preserve bytes, including uncommitted files, before editorial migration."""

import argparse
import hashlib
import json
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "content/fixtures"
DESTINATION = ROOT / "content/archive/2026-09-14-recovery"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", type=Path, default=DESTINATION)
    destination = parser.parse_args().destination.resolve()
    if not destination.is_relative_to(ROOT / "content/archive"):
        raise SystemExit("Fixture archives must remain inside content/archive")
    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / "fixtures.tar.gz"
    if archive.exists():
        raise SystemExit("Archive already exists; refusing to replace it")
    inventory = []
    with tarfile.open(archive, "w:gz") as output:
        for path in sorted(SOURCE.rglob("*")):
            if path.is_file():
                relative = path.relative_to(SOURCE).as_posix()
                data = path.read_bytes()
                inventory.append(
                    {
                        "path": relative,
                        "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(),
                    }
                )
                output.add(path, arcname=relative)
    with tarfile.open(archive) as saved:
        for entry in inventory:
            data = saved.extractfile(entry["path"]).read()
            assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    manifest = {
        "archive": archive.name,
        "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "files": inventory,
    }
    (destination / "inventory.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Archived and verified {len(inventory)} files including local changes")


if __name__ == "__main__":
    main()
