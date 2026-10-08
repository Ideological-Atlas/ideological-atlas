"""Apply the reviewed real-mark adaptations to organisations and regimes."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "content/fixtures"


def main() -> None:
    catalogue_path = FIXTURES / "13_connected_catalogue.json"
    catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    ledger_path = ROOT / "content/editorial/symbol-decisions.json"
    decisions = json.loads(ledger_path.read_text(encoding="utf-8"))
    for decision in decisions:
        if decision["status"] != "reviewed":
            continue
        entity = entities[decision["entity_uuid"]]
        assert entity["entity_type"] in {"organizacion", "regimen"}
        asset = decision["asset_path"]
        assert asset.startswith("Connected/") and ".." not in asset
        path = FIXTURES / "connected-media" / Path(asset).name
        assert path.is_file(), path
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        decision["sha256"] = digest
        entity["media"] = {
            "path": asset,
            "original_path": asset,
            "role": "symbol",
            "alt_es": f"Recreación monocroma del símbolo principal de {entity['name_es']}",
            "alt_en": f"Monochrome recreation of the primary symbol of {entity['name_en']}",
            "source_url": decision["source_url"],
            "author": decision["source_author"],
            "license": decision["source_license"],
            "license_url": decision.get("source_license_url", ""),
            "modifications": (f"{decision['modifications_es']} / {decision['modifications_en']}"),
            "framing": "50% 50%",
            "fit": "cover",
            "style": decision["style"],
        }
    ledger_path.write_text(
        json.dumps(decisions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    catalogue_path.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    manifest_path = FIXTURES / "media-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for row in manifest:
        media = entities[row["entity_uuid"]].get("media")
        row["media"] = media
        if media:
            row["sha256"] = hashlib.sha256(
                (FIXTURES / "connected-media" / Path(media["path"]).name).read_bytes()
            ).hexdigest()
            row["review_status"] = "reviewed"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Applied {len(decisions)} reviewed organisation and regime symbols")


if __name__ == "__main__":
    main()
