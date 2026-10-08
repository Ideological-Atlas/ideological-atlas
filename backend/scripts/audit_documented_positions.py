"""Audit the documented Spanish profiles before they are presented as reviewed.

The audit is deliberately strict about the things the editorial rules promise:
every numeric row has a justification and at least one public source, values do
not collapse into multiples of five, margins are not systematically symmetric,
and each entity cites more than one domain. It also reports how many rows were
resolved by family inference, which is read from the generation checkpoints.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from curated import spain  # noqa: E402
from curated.ids import entity_uuid  # noqa: E402

FIXTURES = ROOT / "content/fixtures"
CATALOGUE = FIXTURES / "13_connected_catalogue.json"
RUNS = ROOT / "content/editorial/position-runs"
MULTIPLE_OF_FIVE_LIMIT = 0.35
SYMMETRIC_MARGIN_LIMIT = 0.80
MIN_DOMAINS = 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args()

    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    profiles = {profile["entity_uuid"]: profile for profile in catalogue["profiles"]}
    sources = {source["uuid"]: source for source in catalogue["sources"]}

    provenance: Counter = Counter()
    for run_dir in RUNS.glob("*"):
        for path in run_dir.glob("*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            for row in (record.get("axes") or {}).values():
                provenance[row.get("provenance") or "unknown"] += 1

    errors: list[str] = []
    pending: list[str] = []
    rows: list[dict] = []
    totals = Counter()
    for item in spain.ALL:
        uuid = entity_uuid(item["name_en"])
        if uuid not in entities:
            continue
        profile = profiles.get(uuid)
        if not profile:
            errors.append(f"sin perfil: {item['name_es']}")
            continue
        if not profile.get("positions"):
            pending.append(f"{item['name_es']} (borrador)")
            continue
        values = [
            position for position in profile["positions"] if position.get("status") == "numeric"
        ]
        without_source = [
            position
            for position in values
            if not position.get("source_ids") or not position.get("justification_es")
        ]
        if without_source:
            errors.append(
                f"{item['name_es']}: {len(without_source)} filas sin fuente o justificación"
            )
        if profile.get("status") != "published":
            pending.append(f"{item['name_es']} (parcial {len(values)} ejes)")
            continue
        multiples = sum(
            1
            for position in values
            if int(position["value"]) % 5 == 0 and int(position["value"]) not in {-100, 0, 100}
        )
        symmetric = sum(
            1
            for position in values
            if int(position["value"]) not in {-100, 0, 100}
            and position.get("margin_left") == position.get("margin_right")
        )
        non_central = sum(1 for position in values if int(position["value"]) not in {-100, 0, 100})
        domains = Counter()
        for position in values:
            for sid in position.get("source_ids") or []:
                url = (sources.get(sid) or {}).get("url") or ""
                host = urlparse(url).netloc
                if host:
                    domains[host] += 1
        ratio_five = multiples / max(1, len(values))
        ratio_symmetric = symmetric / max(1, non_central)
        if ratio_five > MULTIPLE_OF_FIVE_LIMIT:
            errors.append(f"{item['name_es']}: {ratio_five:.0%} de valores múltiplos de cinco")
        if ratio_symmetric > SYMMETRIC_MARGIN_LIMIT:
            errors.append(f"{item['name_es']}: {ratio_symmetric:.0%} de márgenes simétricos")
        if len(domains) < MIN_DOMAINS:
            errors.append(f"{item['name_es']}: solo {len(domains)} dominio(s) citado(s)")
        totals["profiles"] += 1
        totals["values"] += len(values)
        totals["multiples_of_five"] += multiples
        totals["symmetric_margins"] += symmetric
        rows.append(
            {
                "entity": item["name_es"],
                "status": profile.get("status"),
                "axes": len(profile["positions"]),
                "multiples_of_five": round(ratio_five, 3),
                "symmetric_margins": round(ratio_symmetric, 3),
                "domains": len(domains),
            }
        )

    report = {
        "profiles": totals["profiles"],
        "pending": pending,
        "values": totals["values"],
        "multiples_of_five": totals["multiples_of_five"],
        "symmetric_margins": totals["symmetric_margins"],
        "provenance": dict(provenance),
        "errors": errors,
        "rows": rows[: args.limit],
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"perfiles={report['profiles']} valores={report['values']} "
            f"múltiplos_de_cinco={report['multiples_of_five']} "
            f"márgenes_simétricos={report['symmetric_margins']} "
            f"pendientes={len(pending)} provenance={report['provenance']}"
        )
        for row in report["rows"][:12]:
            print(
                f"  {row['entity'][:38]:38s} ejes={row['axes']:3d} "
                f"x5={row['multiples_of_five']:.0%} sim={row['symmetric_margins']:.0%} "
                f"dominios={row['domains']}"
            )
        for error in errors[:30]:
            print(f"  ! {error}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
