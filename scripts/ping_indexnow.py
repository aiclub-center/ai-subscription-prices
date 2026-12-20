#!/usr/bin/env python3
"""Notify IndexNow (Bing, Yandex, Naver…) about the GitHub Pages mirror after a deploy.

Waits until the live Pages build.json shows the stamp just committed, checks the public key
file, then submits every URL from the live sitemap. Without --submit it only validates.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_mirror_site import INDEXNOW_KEY, PAGES_HOST, PAGES_URL  # noqa: E402

ENDPOINT = "https://api.indexnow.org/indexnow"
UA = "aiclub-github-mirror-indexnow/1.0"


def get(url: str) -> bytes:
    with urlopen(Request(f"{url}{'&' if '?' in url else '?'}t={int(time.time())}", headers={"User-Agent": UA}), timeout=30) as resp:
        return resp.read()


def wait_for_deploy(stamp: str, timeout: int) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if json.loads(get(f"{PAGES_URL}/build.json")).get("stamp") == stamp:
                return True
        except Exception as exc:  # Pages may 404 briefly during a deploy
            print(f"waiting for Pages: {exc}")
        time.sleep(20)
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-file", default="docs/build.json")
    parser.add_argument("--wait", type=int, default=0, help="Seconds to wait for the live build stamp to match")
    parser.add_argument("--submit", action="store_true")
    args = parser.parse_args()

    if args.wait:
        stamp = json.loads(Path(args.build_file).read_text(encoding="utf-8"))["stamp"]
        if not wait_for_deploy(stamp, args.wait):
            print("Pages did not publish the new build in time; skip IndexNow")
            return 1
    key_location = f"{PAGES_URL}/{INDEXNOW_KEY}.txt"
    if get(key_location).decode().strip() != INDEXNOW_KEY:
        print("Published IndexNow key does not match")
        return 1
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [n.text for n in ET.fromstring(get(f"{PAGES_URL}/sitemap.xml")).findall("s:url/s:loc", ns) if n.text]
    urls = [u for u in urls if u.startswith(f"{PAGES_URL}/")]
    print(f"Validated {len(urls)} mirror URLs")
    if not args.submit or not urls:
        return 0
    payload = json.dumps({"host": PAGES_HOST, "key": INDEXNOW_KEY, "keyLocation": key_location, "urlList": urls}).encode()
    req = Request(ENDPOINT, data=payload, method="POST", headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
    with urlopen(req, timeout=45) as resp:
        print(f"IndexNow HTTP {resp.status}: {len(urls)} URLs received (this does not confirm indexing)")
        return 0 if resp.status in (200, 202) else 1


if __name__ == "__main__":
    raise SystemExit(main())
