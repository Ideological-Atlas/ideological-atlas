"""Code-native editorial plates, assigned explicitly after reviewing all legacy images.

These are illustrations of subjects, never claimed to be historical flags or official logos.
No name matching, parent matching or score inheritance is involved in media selection.
"""

import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEDIA = ROOT / "content/fixtures/connected-media"

# Explicit original ficha IDs, audited against the contact sheets of all 276 legacy images.
SELECTIONS = {
    "book": [
        1,
        2,
        9,
        10,
        17,
        18,
        19,
        20,
        21,
        22,
        23,
        25,
        39,
        40,
        41,
        42,
        43,
        44,
        45,
        46,
        47,
        48,
        49,
        50,
        51,
        52,
        53,
        54,
        55,
        56,
        58,
        59,
        71,
        72,
        73,
        75,
        79,
        80,
        81,
        82,
        83,
        84,
        85,
        86,
        87,
        88,
        89,
        92,
        93,
        94,
        95,
        96,
        97,
        98,
        99,
        115,
        118,
        124,
        128,
        129,
        130,
        136,
        137,
        138,
        139,
        148,
        151,
        152,
        153,
        154,
        155,
        156,
        157,
        158,
        159,
        160,
        161,
        162,
        163,
        164,
        165,
        166,
        167,
        168,
        171,
        172,
        173,
        174,
        175,
        176,
        177,
        178,
        179,
        181,
        182,
        183,
        185,
        186,
        187,
        188,
        212,
        214,
        227,
        228,
        249,
        250,
        251,
        252,
        253,
        254,
        255,
        256,
        257,
        258,
        260,
        261,
        264,
    ],
    "production": [
        3,
        5,
        6,
        63,
        70,
        114,
        127,
        203,
        237,
        239,
        240,
        241,
        242,
        243,
        244,
        245,
        246,
        247,
        263,
        275,
    ],
    "assembly": [
        4,
        11,
        12,
        13,
        26,
        66,
        68,
        78,
        90,
        100,
        102,
        140,
        141,
        170,
        184,
        225,
        234,
        235,
        236,
        259,
        265,
        266,
        267,
        268,
        271,
        272,
        273,
    ],
    "network": [
        7,
        8,
        69,
        101,
        106,
        107,
        120,
        121,
        122,
        123,
        131,
        132,
        133,
        134,
        135,
        143,
        144,
        145,
        146,
        147,
        150,
        231,
        274,
        276,
    ],
    "institution": [14, 16, 24, 57, 64, 65, 91],
    "world": [
        27,
        28,
        35,
        36,
        37,
        38,
        76,
        77,
        103,
        104,
        105,
        109,
        110,
        111,
        112,
        116,
        117,
        119,
        169,
        189,
        190,
        191,
        192,
        193,
        194,
        195,
        196,
        197,
        198,
        199,
        200,
        201,
        202,
    ],
    "ecology": [30, 31, 61, 108, 125, 204, 205, 206, 207, 208, 209, 238, 248, 262],
    "care": [32, 210, 211, 213, 229, 232],
    "equality": [29, 142, 149, 215, 216, 217, 218, 219, 220, 221, 222, 223, 224, 226, 230],
    "peace": [15, 33, 34],
    "science": [60, 67, 126, 233],
    "workers": [62, 74, 113],
}

MOTIFS = {
    "book": (
        "Libro abierto",
        "Open book",
        '<path d="M190 102q55-20 110 12 55-32 110-12v150q-55-20-110 12-55-32-110-12Z"/><path d="M300 114v150m-86-124 62 12m-62 28 62 12m48-40 62-12m-62 52 62-12"/>',
    ),
    "production": (
        "Producción y organización económica",
        "Production and economic organisation",
        '<path d="M178 253V125l80 48v-48l80 48v-48l70 48V92h24v161Z"/><path d="M210 216h25m40 0h25m40 0h25"/>',
    ),
    "assembly": (
        "Representación y deliberación",
        "Representation and deliberation",
        '<path d="M165 246a135 135 0 0 1 270 0m-35 0a100 100 0 0 0-200 0m35 0a65 65 0 0 1 130 0"/><path d="M280 240v-38h40v38m-163-14 43 8m9-82 30 30m63-75v42m62 3-28 30m59 52 43-8"/>',
    ),
    "network": (
        "Red descentralizada",
        "Decentralised network",
        '<path d="m225 112 145 5 52 118-132 27-97-62Z M225 112l65 150m80-145-177 83m229 35-197-123"/><circle cx="225" cy="112" r="13"/><circle cx="370" cy="117" r="13"/><circle cx="422" cy="235" r="13"/><circle cx="290" cy="262" r="13"/><circle cx="193" cy="200" r="13"/>',
    ),
    "institution": (
        "Instituciones y autoridad",
        "Institutions and authority",
        '<path d="m178 142 122-60 122 60Zm12 26h220m-210 91h200m-190-89v85m57-85v85m57-85v85m57-85v85"/>',
    ),
    "world": (
        "Relaciones entre territorios",
        "Relations between territories",
        '<circle cx="300" cy="175" r="91"/><ellipse cx="300" cy="175" rx="43" ry="91"/><path d="M209 175h182m-169-46h156m-156 92h156M155 90l27 20m243 138 25 23"/>',
    ),
    "ecology": (
        "Relación entre sociedad y medio ambiente",
        "Society and the environment",
        '<path d="M270 264V145m0 57c-85 0-97-61-99-102 77-4 113 32 99 102Zm0-36c-2-87 64-97 134-100-5 77-42 111-134 100Z m-50 97h128"/>',
    ),
    "care": (
        "Cuidados y protección",
        "Care and protection",
        '<path d="m168 198 65 51h120l79-65m-240-1 62 27h75q32 0 32-24h-76l-43-32h-56m98-14c-83-51-35-101 7-62 43-39 89 11-7 62Z"/>',
    ),
    "equality": (
        "Igualdad y derechos",
        "Equality and rights",
        '<path d="M300 89v172m-66 0h132M200 129h200m-182 3-38 83h76Zm162 0-38 83h76Z"/><circle cx="300" cy="91" r="10"/>',
    ),
    "peace": (
        "Rama de olivo y acción no violenta",
        "Olive branch and non-violent action",
        '<path d="M201 263q117-62 190-175M248 227q-40-73-29-104 61 21 47 88m25-25q-19-74 9-106 43 39 9 95m28-44q-1-58 35-74 22 39-23 64m-99 105q63 18 103-12-24-39-85-10"/>',
    ),
    "science": (
        "Conocimiento y tecnología",
        "Knowledge and technology",
        '<circle cx="300" cy="176" r="14"/><ellipse cx="300" cy="176" rx="118" ry="42"/><ellipse cx="300" cy="176" rx="118" ry="42" transform="rotate(60 300 176)"/><ellipse cx="300" cy="176" rx="118" ry="42" transform="rotate(120 300 176)"/>',
    ),
    "workers": (
        "Trabajo y cooperación",
        "Labour and cooperation",
        '<path d="M165 226v-81l70 26 65-30 70 30 65-26v81l-65 24-70-36-65 36Zm70-55 65 43 70-43M235 250v-79m135 79v-79"/>',
    ),
}


def main():
    path = ROOT / "content/fixtures/13_connected_catalogue.json"
    data = json.loads(path.read_text())
    old = json.loads((ROOT / "content/fixtures/05_ideologies.json").read_text())
    identities = {
        row["fields"]["uuid"].replace("-", ""): row["pk"]
        for row in old
        if row["model"] == "ideology.ideology"
    }
    selection = {pk: motif for motif, pks in SELECTIONS.items() for pk in pks}
    ledger_path = ROOT / "content/editorial/illustration-decisions.json"
    decisions = json.loads(ledger_path.read_text()) if ledger_path.exists() else []
    for entity in data["entities"]:
        pk = identities.get(entity["uuid"])
        if not pk or entity.get("media") or entity["status"] == "retired":
            continue
        if pk not in selection:
            raise ValueError(f"No explicit media decision for {pk}: {entity['name_es']}")
        motif = selection[pk]
        es, en, paths = MOTIFS[motif]
        filename = entity["uuid"] + "-editorial.svg"
        color = html.escape(entity["color"])
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 360"><rect width="600" height="360" fill="{color}"/><rect width="600" height="360" fill="#101827" opacity=".4"/><circle cx="520" cy="10" r="220" fill="white" opacity=".04"/><circle cx="35" cy="365" r="240" fill="white" opacity=".05"/><g fill="none" stroke="#fff8e8" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">{paths}</g><path d="M236 306h128" stroke="#fff8e8" stroke-width="2" opacity=".45"/></svg>\n'
        (MEDIA / filename).write_text(svg)
        media = {
            "path": "Connected/" + filename,
            "original_path": "Connected/" + filename,
            "role": "editorial",
            "alt_es": f"{es}: ilustración editorial de {entity['name_es']}; no es un emblema oficial",
            "alt_en": f"{en}: editorial illustration for {entity['name_en']}; not an official emblem",
            "source_url": "Connected/" + filename,
            "author": "Atlas Ideológico · ilustración vectorial editorial creada con asistencia de IA",
            "license": "Original project artwork; not an official emblem",
            "license_url": "",
            "modifications": "Original vector illustration; no third-party raster assets incorporated.",
            "framing": "50% 50%",
        }
        entity["media"] = media
        decisions.append(
            {
                "legacy_pk": pk,
                "entity_uuid": entity["uuid"],
                "motif": motif,
                "reason": f"Explicit subject illustration ({en}); replaces unverifiable or misleading pseudo-heraldic flag.",
                "sha256": hashlib.sha256(svg.encode()).hexdigest(),
            }
        )
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    ledger_path.write_text(json.dumps(decisions, ensure_ascii=False, indent=2) + "\n")
    print(f"Assigned {len(decisions)} explicitly selected editorial illustrations")


if __name__ == "__main__":
    main()
