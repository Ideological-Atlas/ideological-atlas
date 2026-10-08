"""Resolve explicit page candidates; cache identity and licensed Commons files offline.

No fuzzy search result is ever accepted. Disambiguations, missing pages and person/current
mismatches stay unresolved. Wikidata supplies the language links for the same identity.
"""

import argparse
import hashlib
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
EDITORIAL = ROOT / "content/editorial"
FIXTURE = ROOT / "content/fixtures/13_connected_catalogue.json"
MEDIA = ROOT / "content/fixtures/connected-media"


def fetch(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urlopen(
                Request(
                    url,
                    headers={
                        "User-Agent": "IdeologicalAtlasEditorial/1.0 (local research; https://ideologicalatlas.com)"
                    },
                ),
                timeout=35,
            ) as response:
                return response.read()
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    raise RuntimeError("Unreachable")


def api(host: str, **params) -> dict:
    return json.loads(fetch(f"https://{host}/w/api.php?" + urlencode({"format": "json", **params})))


def plain(value: str) -> str:
    return html.unescape(re.sub("<[^>]+>", "", value)).strip()


def verify(candidate: dict) -> dict:
    cache = EDITORIAL / "wikipedia-cache" / (candidate["uuid"] + ".json")
    if cache.exists():
        previous = json.loads(cache.read_text())
        if (previous.get("title"), previous.get("language")) == (
            candidate["title"],
            candidate["language"],
        ) and previous.get("reason") not in {"KeyError", "HTTPError", "TimeoutError"}:
            return previous
    result = {**candidate, "checked": "2026-09-14", "status": "unresolved"}
    try:
        response = api(
            f"{candidate['language']}.wikipedia.org",
            action="query",
            titles=candidate["title"],
            prop="pageprops|info|pageimages",
            inprop="url",
            redirects=1,
            pithumbsize=640,
        )
        page = next(iter(response["query"]["pages"].values()))
        props = page.get("pageprops", {})
        if "missing" in page or "disambiguation" in props or not props.get("wikibase_item"):
            result["reason"] = "missing_or_ambiguous_page"
        else:
            qid = props["wikibase_item"]
            wikidata = api(
                "www.wikidata.org",
                action="wbgetentities",
                ids=qid,
                props="sitelinks/urls|claims|descriptions",
                sitefilter="eswiki|enwiki",
                languages="es|en",
            )["entities"][qid]
            classes = [
                claim.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
                for claim in wikidata.get("claims", {}).get("P31", [])
            ]
            if (candidate.get("expected") == "person") != ("Q5" in classes):
                result["reason"] = "person_current_identity_mismatch"
            else:
                links = {
                    site[:2]: data["url"]
                    for site, data in wikidata.get("sitelinks", {}).items()
                    if site in {"eswiki", "enwiki"}
                }
                result.update(
                    status="verified",
                    wikidata_id=qid,
                    wikipedia_urls=links,
                    canonical_title=page["title"],
                    canonical_url=page["canonicalurl"],
                    descriptions=wikidata.get("descriptions", {}),
                    pageimage=page.get("pageimage"),
                    revision=page["lastrevid"],
                    classes=classes,
                )
    except Exception as error:
        result["reason"] = type(error).__name__
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def licensed_media(entity: dict, verified: dict) -> dict | None:
    filename = verified.get("pageimage")
    if not filename:
        return None
    cache = EDITORIAL / "media-cache" / (entity["uuid"] + ".json")
    if cache.exists():
        return json.loads(cache.read_text())
    try:
        response = api(
            "commons.wikimedia.org",
            action="query",
            titles="File:" + filename,
            prop="imageinfo",
            iiprop="url|extmetadata",
            iiurlwidth=640,
        )
        page = next(iter(response["query"]["pages"].values()))
        info = page["imageinfo"][0]
        metadata = info["extmetadata"]
        license_name = plain(metadata.get("LicenseShortName", {}).get("value", ""))
        if not any(
            allowed in license_name.lower()
            for allowed in (
                "cc by",
                "cc0",
                "public domain",
                "pd",
                "attribution",
                "copyrighted free use",
            )
        ):
            return None
        if not info.get("thumburl"):
            return None
        MEDIA.mkdir(exist_ok=True)
        original_ext = Path(urlparse(info["url"]).path).suffix
        derived_ext = Path(urlparse(info["thumburl"]).path).suffix
        original = entity["uuid"] + "-original" + original_ext
        derived = entity["uuid"] + derived_ext
        for name, url in ((original, info["url"]), (derived, info["thumburl"])):
            path = MEDIA / name
            if not path.exists():
                path.write_bytes(fetch(url))
        result = {
            "path": "Connected/" + derived,
            "original_path": "Connected/" + original,
            "role": "portrait" if entity["entity_type"] == "figura" else "symbol",
            "alt_es": (
                "Retrato de " if entity["entity_type"] == "figura" else "Imagen representativa de "
            )
            + entity["name_es"],
            "alt_en": (
                "Portrait of " if entity["entity_type"] == "figura" else "Representative image of "
            )
            + entity["name_en"],
            "source_url": info["descriptionurl"],
            "author": plain(metadata.get("Artist", {}).get("value", "")),
            "license": license_name,
            "license_url": metadata.get("LicenseUrl", {}).get("value", ""),
            "modifications": "Wikimedia thumbnail; displayed with CSS framing, original retained.",
            "framing": "50% 30%",
            "sha256": hashlib.sha256((MEDIA / derived).read_bytes()).hexdigest(),
        }
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        return result
    except Exception:
        return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--media", action="store_true")
    args = parser.parse_args()
    catalogue = json.loads(FIXTURE.read_text())
    entities = {entity["uuid"]: entity for entity in catalogue["entities"]}
    candidates = json.loads((EDITORIAL / "wikipedia-candidates.json").read_text())
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, result in enumerate(pool.map(verify, candidates)):
            results.append(result)
            entity = entities[result["uuid"]]
            if result["status"] == "verified":
                entity.update(
                    wikipedia_urls=result["wikipedia_urls"],
                    wikidata_id=result["wikidata_id"],
                    wikipedia_checked=result["checked"],
                )
                # External descriptions are untrusted candidates, not reviewed editorial copy.
                # Keep them in the evidence cache; never overwrite catalogue descriptions here.
                if args.media and entity["entity_type"] in {"figura", "organizacion", "regimen"}:
                    entity["media"] = licensed_media(entity, result)
            if (index + 1) % 25 == 0:
                print(f"Checked {index + 1}/{len(candidates)} identities", flush=True)
    FIXTURE.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n")
    (EDITORIAL / "wikipedia-review.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Verified {sum(r['status'] == 'verified' for r in results)} identities; all unresolved links remain hidden"
    )


if __name__ == "__main__":
    main()
