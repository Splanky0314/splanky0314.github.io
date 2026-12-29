#!/usr/bin/env python3
"""Check that a post is ready to publish: no local images left, all CDN images live.

The CDN repository is served by GitHub Pages, so pushed images return 404 until
the Pages deployment finishes. This script polls until every image responds.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from create_post import (
    DEFAULT_CDN_BASE_URL,
    HTML_IMAGE_RE,
    MARKDOWN_IMAGE_RE,
    local_image_reference,
)

LEGACY_CDN_RE = re.compile(r"https?://\w+\.jsdelivr\.net/gh/splanky0314/CDN", re.IGNORECASE)
FRONT_MATTER_IMAGE_RE = re.compile(r"^\s*(?:banner|image|path):\s*(\S.*?)\s*$")


def image_refs(content: str) -> list[str]:
    refs: list[str] = []
    lines = content.splitlines()
    in_front_matter = bool(lines) and lines[0].strip() == "---"
    in_fence = False

    for index, line in enumerate(lines):
        if in_front_matter:
            if index and line.strip() == "---":
                in_front_matter = False
            elif match := FRONT_MATTER_IMAGE_RE.match(line):
                refs.append(match.group(1).strip("\"'"))
            continue
        if re.match(r"\s*(```|~~~)", line):
            in_fence = not in_fence
            continue
        if not in_fence:
            refs.extend(m.group(2).strip("<>") for m in MARKDOWN_IMAGE_RE.finditer(line))
            refs.extend(m.group(3) for m in HTML_IMAGE_RE.finditer(line))

    return list(dict.fromkeys(refs))


def status(url: str) -> str:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "cdn-image-check"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return str(response.status)
    except urllib.error.HTTPError as exc:
        return str(exc.code)
    except (urllib.error.URLError, TimeoutError) as exc:
        return f"error: {exc}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("post", help="Post Markdown path")
    parser.add_argument("--timeout", type=int, default=300, help="Seconds to wait for deployment")
    args = parser.parse_args(argv)

    refs = image_refs(Path(args.post).read_text(encoding="utf-8"))
    # A leading slash is a file served by the blog repository itself (assets/...).
    local = [ref for ref in refs if local_image_reference(ref) and not ref.startswith("/")]
    legacy = [ref for ref in refs if LEGACY_CDN_RE.match(ref)]
    for ref in local:
        print(f"LOCAL  {ref}")
    for ref in legacy:
        print(f"LEGACY {ref}")
    if local or legacy:
        print("Not ready: convert these references before publishing.")
        return 1

    pending = [ref for ref in refs if ref.startswith(f"{DEFAULT_CDN_BASE_URL}/")]
    total = len(pending)
    deadline = time.monotonic() + args.timeout
    while True:
        results = {url: status(url) for url in pending}
        pending = [url for url in pending if results[url] != "200"]
        if not pending:
            print(f"Ready: {total} CDN image(s) return 200.")
            return 0
        if time.monotonic() >= deadline:
            for url in pending:
                print(f"{results[url]}  {url}")
            print(f"Not ready: {len(pending)} of {total} CDN image(s) unavailable.")
            return 1
        print(f"Waiting for GitHub Pages: {len(pending)} of {total} not available yet.", flush=True)
        time.sleep(10)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
