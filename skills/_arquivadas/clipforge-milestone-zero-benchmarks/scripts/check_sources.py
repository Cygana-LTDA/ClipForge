"""Validate read-only Marco 0 source access and optional stock provenance."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path


USER_AGENT = "ClipForge-Milestone-Zero/0.1"


def request_json(url: str, headers: dict[str, str]) -> tuple[dict, dict[str, str]]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response), dict(response.headers.items())


def fetch_trends(geo: str, output_dir: Path) -> dict:
    url = f"https://trends.google.com/trending/rss?geo={urllib.parse.quote(geo)}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read()
        content_type = response.headers.get("Content-Type")
        status = response.status
    root = ET.fromstring(payload)
    items = root.findall("./channel/item")
    path = output_dir / f"google-trends-{geo}.xml"
    path.write_bytes(payload)
    return {"geo": geo, "url": url, "status": status, "contentType": content_type, "items": len(items), "sha256": hashlib.sha256(payload).hexdigest(), "artifact": str(path.resolve())}


def stock_checks(download: bool, output_dir: Path) -> dict:
    result: dict[str, dict] = {}
    pexels_key = os.getenv("PEXELS_API_KEY")
    if pexels_key:
        data, headers = request_json("https://api.pexels.com/v1/search?query=mountain&orientation=landscape&per_page=1", {"Authorization": pexels_key})
        photo = data["photos"][0]
        result["pexels"] = {"status": "searched", "id": photo["id"], "pageUrl": photo["url"], "contributor": photo["photographer"], "contributorUrl": photo["photographer_url"], "assetUrl": photo["src"]["large"], "rateLimit": {key: headers.get(key) for key in ("X-Ratelimit-Limit", "X-Ratelimit-Remaining", "X-Ratelimit-Reset")}}
    else:
        result["pexels"] = {"status": "blocked", "reason": "PEXELS_API_KEY is not available"}

    pixabay_key = os.getenv("PIXABAY_API_KEY")
    if pixabay_key:
        url = "https://pixabay.com/api/?" + urllib.parse.urlencode({"key": pixabay_key, "q": "mountain", "orientation": "horizontal", "per_page": 3})
        data, headers = request_json(url, {})
        photo = data["hits"][0]
        result["pixabay"] = {"status": "searched", "id": photo["id"], "pageUrl": photo["pageURL"], "contributor": photo["user"], "contributorId": photo["user_id"], "assetUrl": photo["largeImageURL"], "rateLimit": {key: headers.get(key) for key in ("X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset")}}
    else:
        result["pixabay"] = {"status": "blocked", "reason": "PIXABAY_API_KEY is not available"}

    if download:
        for provider, item in result.items():
            if item.get("status") != "searched":
                continue
            target = output_dir / f"{provider}-{item['id']}.jpg"
            request = urllib.request.Request(item["assetUrl"], headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = response.read()
            target.write_bytes(payload)
            item.update({"status": "downloaded-for-benchmark-only", "artifact": str(target.resolve()), "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)})
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--geo", action="append", default=[])
    parser.add_argument("--download-stock-assets", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    geos = args.geo or ["US", "BR"]
    report = {"checkedAt": datetime.now(timezone.utc).isoformat(), "googleTrends": [fetch_trends(geo, args.output_dir) for geo in geos], "stock": stock_checks(args.download_stock_assets, args.output_dir), "vidiq": {"status": "blocked", "reason": "No official vidIQ integration is exposed to this script; never infer account balance or cost"}}
    (args.output_dir / "source-results.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
