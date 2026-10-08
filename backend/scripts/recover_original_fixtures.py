"""Recover the pre-metadata snapshot, including the unchanged uncommitted definitions."""

import hashlib
import io
import json
import subprocess
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "content/archive"


def main() -> None:
    destination = ARCHIVE / "2026-09-14-original-fixtures.tar.gz"
    if destination.exists():
        raise SystemExit("Original archive exists; refusing to overwrite")
    manifest = json.loads((ARCHIVE / "2026-09-14-fixtures-manifest.json").read_text())
    original_ideologies = subprocess.check_output(
        ["git", "show", "HEAD:content/fixtures/05_ideologies.json"], cwd=ROOT
    )
    assert (
        hashlib.sha256(original_ideologies).hexdigest() == manifest["files"]["05_ideologies.json"]
    )
    corrections = []
    inventory = []
    recovery = ARCHIVE / "2026-09-14-recovery/fixtures.tar.gz"
    with tarfile.open(recovery) as current, tarfile.open(destination, "w:gz") as output:
        for member in current.getmembers():
            if member.name not in manifest["files"] and not member.name.startswith("flags/"):
                continue
            data = (
                original_ideologies
                if member.name == "05_ideologies.json"
                else current.extractfile(member).read()
            )
            digest = hashlib.sha256(data).hexdigest()
            expected = manifest["files"].get(member.name)
            if expected and expected != digest:
                head = subprocess.check_output(
                    ["git", "show", "HEAD:content/fixtures/" + member.name], cwd=ROOT
                )
                assert head == data, "Unexplained source mismatch"
                corrections.append(
                    {
                        "path": member.name,
                        "previous_manifest_hash": expected,
                        "verified_hash": digest,
                        "reason": "Previous manifest transcription error; current bytes equal Git HEAD.",
                    }
                )
            info = tarfile.TarInfo(member.name)
            info.size = len(data)
            output.addfile(info, io.BytesIO(data))
            inventory.append({"path": member.name, "bytes": len(data), "sha256": digest})
    with tarfile.open(destination) as output:
        for entry in inventory:
            assert (
                hashlib.sha256(output.extractfile(entry["path"]).read()).hexdigest()
                == entry["sha256"]
            )
    (ARCHIVE / "2026-09-14-original-inventory.json").write_text(
        json.dumps(
            {
                "archive": destination.name,
                "sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
                "corrections": corrections,
                "files": inventory,
            },
            indent=2,
        )
        + "\n"
    )
    print(
        f"Verified original snapshot: {len(inventory)} files, {len(corrections)} manifest corrections"
    )


if __name__ == "__main__":
    main()
