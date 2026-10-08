"""Record the reviewed silhouettes generated for the remaining figures."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / "content/editorial/silhouette-review.json"

SILHOUETTES = {
    "cfd527f4bf195f7fb1db794c37aa04b8": (
        "Vladimir Lenin",
        "bald high forehead, sparse side hair, narrow long face, prominent nose, pointed goatee and moustache, near-frontal angle",
    ),
    "f7687fc487e65cc08c0ce3ee5453279f": (
        "Mao Zedong",
        "broad rounded face, high forehead, short dark side hair, broad nose, full cheeks and high-collar jacket",
    ),
    "24b17ffe9b415610b497504b5e33f4dc": (
        "Fidel Castro",
        "broad long face, thick wavy beard, full dark hair, prominent nose, heavy brows and military jacket",
    ),
    "599f6afb8a6f552ca0ed5f1d2c07c884": (
        "Salvador Allende",
        "bald crown, dark side hair, rectangular glasses, broad nose, narrow moustache, long face and formal suit",
    ),
    "f362026ba0185529bff5ec403fb2d284": (
        "Juan Domingo Perón",
        "slicked side-parted hair, broad forehead, strong brows, prominent nose, square jaw and formal jacket",
    ),
    "7a0c830ac58f54df8d6c3641a63338d1": (
        "Getúlio Vargas",
        "bald high forehead, side hair, round face, nose, narrow moustache and formal suit",
    ),
    "d64a2bc4bf165c9bb6b16229e0793d1f": (
        "Winston Churchill",
        "round stocky head, receding hair, heavy brows, broad nose, jowls, small moustache and bow tie",
    ),
    "2cb5c6fdaedd56499d7afc029ab0ddf3": (
        "Charles de Gaulle",
        "exceptionally tall narrow head, high forehead, receding hairline, long nose, large ears and angular jaw",
    ),
    "7e781f71084a54578b07643c2058d785": (
        "Ronald Reagan",
        "swept-back hair, broad forehead, strong brows, long nose, square jaw, smile and formal jacket",
    ),
    "70d6ba8f32de58cf98ce0c08f01b1ed6": (
        "Barack Obama",
        "tall narrow face, short close-cropped hair, prominent ears, long nose, high cheekbones and strong jaw",
    ),
    "2ce6cd6a62f759048bfd0f0436eab712": (
        "Angela Merkel",
        "short layered bob with fringe, broad forehead, rounded face, narrow nose, thin lips and blazer neckline",
    ),
    "3aa1e8f57e525a929f0b41c8bce65a36": (
        "Emmanuel Macron",
        "short side-parted hair, high forehead, long narrow face, large ears, pointed nose and clean-shaven jaw",
    ),
    "ab80e6078e3554af8f42032e65c64c69": (
        "Giorgia Meloni",
        "long light wavy hair, side part, oval face, cheekbones, narrow nose, small mouth and blazer neckline",
    ),
    "0e89fa07dad253238f6bb05dab0b6f01": (
        "Gamal Abdel Nasser",
        "broad oval face, high forehead, thick side-parted hair, strong brows, broad nose and full lips",
    ),
    "ac77e2d1a39c5df8937c38b49cedeffe": (
        "Mustafa Kemal Atatürk",
        "slicked-back hair, high forehead, angular brows, long nose, thin moustache and angular jaw",
    ),
    "f06d9445b3a15f1bacf0f5e8d50f3f75": (
        "Ruhollah Jomeini",
        "large black turban, broad face, prominent nose, full beard and dark robe",
    ),
    "4a31acdcc651550abb017a368f3f3433": (
        "Luiz Inácio Lula da Silva",
        "broad rounded face, short hair, prominent ears, strong brow, full beard, moustache and formal jacket",
    ),
    "e22820729e4f5f62bad7f8ef7b531817": (
        "Jair Bolsonaro",
        "broad oval face, swept side-parted hair, receding hairline, prominent ears, brows, nose and moustache",
    ),
    "670981cd766659dbb0e9c6c0ee5a2611": (
        "Evo Morales",
        "short straight dark hair, broad rounded face, strong brows, cheekbones, broad nose and formal jacket",
    ),
    "ea9eb21d8fd6568180e066169f4b7196": (
        "Narendra Modi",
        "distinctive white hair and beard, high forehead, broad rounded face, prominent ears, strong brows, broad nose and formal jacket",
    ),
}

CORRECTED = {
    "7a0c830ac58f54df8d6c3641a63338d1",
    "7e781f71084a54578b07643c2058d785",
    "3aa1e8f57e525a929f0b41c8bce65a36",
    "f06d9445b3a15f1bacf0f5e8d50f3f75",
    "4a31acdcc651550abb017a368f3f3433",
    "ea9eb21d8fd6568180e066169f4b7196",
}


def prompt(name: str, traits: str) -> str:
    base = (
        f"Use case: scientific-educational. Asset type: neutral political encyclopedia atlas avatar. "
        f"Image 1 is the exact identity reference photograph of {name}; an approved atlas silhouette "
        "is style reference only, not identity. Create ONE square black silhouette bust. "
        f"Preserve the actual identity: {traits}. Render the whole head, face, hair, neck, clothing "
        "and shoulders as one continuous solid black mass. Allow only 3-5 small white negative-space "
        "cuts for brows, nose, mouth and collar. Pure black #000000 on pure white #ffffff, centered "
        "square canvas, full head and shoulders, 10% white safety padding, flat bottom. Crisp flat "
        "paper-cut editorial style, legible at 64 pixels. No white face or skin, no broad white facial "
        "or beard patches, no grey, shading, gradients, texture, photo detail, text, badges, logos, "
        "medals, insignia, slogans or invented features. Remove background clutter and hands. Neutral "
        "documentary identification only; likeness and actual proportions are more important than "
        "forcing a profile."
    )
    if name in {
        "Getúlio Vargas",
        "Ronald Reagan",
        "Emmanuel Macron",
        "Ruhollah Jomeini",
        "Luiz Inácio Lula da Silva",
        "Narendra Modi",
    }:
        return (
            base
            + " Final correction: replace every broad white area inside the face or beard with solid black; keep white only as tiny negative-space cuts and the outer background."
        )
    return base


def main() -> None:
    decisions = json.loads(REVIEW.read_text())
    seen = set()
    for decision in decisions:
        uuid = decision["entity_uuid"]
        if uuid not in SILHOUETTES:
            continue
        name, traits = SILHOUETTES[uuid]
        decision.update(
            name=name,
            path=f"Connected/{uuid}-silhouette-v1.png",
            status="reviewed",
            reviewed_at="2026-09-15",
            tool="built-in image_gen",
            prompt=prompt(name, traits),
            review_note=(
                f"Visually inspected generated black silhouette; preserved {traits}."
                + (
                    " Final fill correction applied to remove broad white facial areas."
                    if uuid in CORRECTED
                    else ""
                )
            ),
        )
        seen.add(uuid)
    assert seen == set(SILHOUETTES), set(SILHOUETTES) - seen
    REVIEW.write_text(json.dumps(decisions, ensure_ascii=False, indent=2) + "\n")
    print(f"Recorded {len(seen)} reviewed generated silhouettes")


if __name__ == "__main__":
    main()
