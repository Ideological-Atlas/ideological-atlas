"""Apply explicitly reviewed, locally saved silhouettes without touching references."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"


def main():
    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    catalogue = json.loads(catalogue_path.read_text())
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    decisions_path = ROOT / "content/editorial/silhouette-review.json"
    decisions = json.loads(decisions_path.read_text())
    for decision in decisions:
        if decision["status"] != "reviewed":
            continue
        entity = entities[decision["entity_uuid"]]
        assert entity["entity_type"] == "figura"
        # The reviewed path is authoritative, even when older derivatives remain.
        asset = decision["path"]
        assert asset.startswith("Connected/") and ".." not in asset
        path = FIXTURES / "connected-media" / Path(asset).name
        assert path.is_file(), path
        media = entity["media"]
        if reference := decision.get("reference_media"):
            allowed = {"original_path", "source_url", "license", "license_url"}
            assert set(reference) == allowed, "Reference override must include complete provenance"
            assert (FIXTURES / "connected-media" / Path(reference["original_path"]).name).is_file()
            media.update(reference)
        media.update(
            path=asset,
            style="silhouette",
            role="portrait",
            fit="contain",
            framing="50% 50%",
            alt_es=f"Silueta en blanco y negro de {entity['name_es']}",
            alt_en=f"Black-and-white silhouette of {entity['name_en']}",
            author=decision["author"],
            modifications=decision.get(
                "modifications",
                "AI-assisted editorial black silhouette derived from the credited reference. "
                "Not a photograph; no endorsement implied. Original reference retained unchanged. "
                + decision["review_note"],
            ),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        )
        # The derivative retains the reference licence, including share-alike obligations.
        if media["license"] == "Attribution" and not media.get("license_url"):
            media["license_url"] = media["source_url"]
    catalogue_path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n")
    manifest_path = FIXTURES / "media-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for row in manifest:
        media = entities[row["entity_uuid"]].get("media")
        if media:
            row["media"] = media
            row["sha256"] = hashlib.sha256(
                (FIXTURES / "connected-media" / Path(media["path"]).name).read_bytes()
            ).hexdigest()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    decisions_path.write_text(
        json.dumps(decisions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Applied {sum(row['status'] == 'reviewed' for row in decisions)} reviewed silhouettes")


if __name__ == "__main__":
    main()
