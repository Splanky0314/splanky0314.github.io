#!/usr/bin/env python3
"""Create a DaeunWorld Jekyll post from an approved Markdown draft."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, unquote
from zoneinfo import ZoneInfo


DEFAULT_CDN_ROOT = "/Users/daeunkim/Dev/DaeunWorld-CDN"
DEFAULT_CDN_BASE_URL = "https://daeunworld.xyz/CDN"
# 본문 폭의 2배(레티나)를 넘는 사진은 CDN 트래픽만 늘리므로 긴 변 기준으로 줄인다.
DEFAULT_MAX_EDGE = 1600
RESIZABLE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
LARGE_IMAGE_BYTES = 1024 * 1024
FORBIDDEN_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
FRONT_MATTER_RE = re.compile(r"\A---\s*\n.*?\n---\s*\n?", re.DOTALL)
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".avif"}
MARKDOWN_IMAGE_RE = re.compile(r"!\[([^\]\n]*)\]\((<[^>\n]+>|[^)\s\n]+)([^)\n]*)\)")
HTML_IMAGE_RE = re.compile(r'(<img\b[^>]*?\bsrc\s*=\s*)(["\'])([^"\']+)(\2)', re.IGNORECASE)


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def normalize_category(value: str) -> str:
    category = value.strip().strip("/")
    if not category or "/" in category or "\\" in category:
        raise ValueError("category must be a single _posts directory name")
    return category


def split_tags(raw_tags: list[str]) -> list[str]:
    tags: list[str] = []
    for raw in raw_tags:
        for tag in raw.split():
            clean = tag.strip()
            if clean and clean not in tags:
                tags.append(clean)
    return tags


def split_url_suffix(ref: str) -> tuple[str, str]:
    match = re.match(r"\A([^?#]*)([?#].*)?\Z", ref)
    if not match:
        return ref, ""
    return match.group(1), match.group(2) or ""


def local_image_reference(ref: str) -> bool:
    stripped = ref.strip()
    if not stripped:
        return False
    if re.match(r"\A(?:https?:)?//", stripped, re.IGNORECASE):
        return False
    if re.match(r"\A(?:data|mailto):", stripped, re.IGNORECASE):
        return False
    if stripped.startswith("#"):
        return False
    if "{{" in stripped or "{%" in stripped:
        return False

    path_part, _ = split_url_suffix(stripped)
    return Path(path_part).suffix.lower() in IMAGE_EXTENSIONS


def resolve_local_image(ref: str, source_dir: Path, repo_root: Path) -> tuple[Path, str]:
    path_part, suffix = split_url_suffix(ref.strip())
    decoded = unquote(path_part)
    image_path = Path(decoded)
    candidates: list[Path]

    if image_path.is_absolute():
        candidates = [image_path]
    else:
        candidates = [source_dir / image_path, repo_root / image_path]

    for candidate in candidates:
        resolved = candidate.expanduser().resolve()
        if resolved.is_file():
            return resolved, suffix

    searched = ", ".join(str(candidate) for candidate in candidates)
    raise ValueError(f"missing local image {ref!r}; searched {searched}")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def format_bytes(size: int) -> str:
    return f"{size / 1024 / 1024:.1f} MB"


def image_dimensions(path: Path) -> tuple[int, int] | None:
    try:
        result = subprocess.run(
            ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return None
    width = re.search(r"pixelWidth:\s*(\d+)", result.stdout)
    height = re.search(r"pixelHeight:\s*(\d+)", result.stdout)
    if result.returncode != 0 or not width or not height:
        return None
    return int(width.group(1)), int(height.group(1))


def resize_image(source_abs: Path, out: Path, max_edge: int) -> str | None:
    """Shrink a PNG/JPEG to max_edge into out; return a note, or None when kept as-is."""
    if source_abs.suffix.lower() not in RESIZABLE_EXTENSIONS:
        return None
    dims = image_dimensions(source_abs)
    if not dims or max(dims) <= max_edge:
        return None
    result = subprocess.run(
        ["sips", "-Z", str(max_edge), str(source_abs), "--out", str(out)],
        capture_output=True,
    )
    # 재인코딩으로 오히려 커지면 원본을 그대로 올린다.
    if result.returncode != 0 or not out.is_file() or out.stat().st_size >= source_abs.stat().st_size:
        return None
    new_dims = image_dimensions(out) or ("?", "?")
    return (
        f"resized {dims[0]}x{dims[1]} -> {new_dims[0]}x{new_dims[1]}, "
        f"{format_bytes(source_abs.stat().st_size)} -> {format_bytes(out.stat().st_size)}"
    )


def target_available(target_abs: Path, source_sha: str, planned_shas: dict[Path, str]) -> bool:
    if target_abs.is_file():
        return file_sha256(target_abs) == source_sha

    planned_sha = planned_shas.get(target_abs)
    if planned_sha:
        return planned_sha == source_sha

    return not target_abs.exists()


def available_target_rel(cdn_root: Path, subdir: Path, source_abs: Path, source_sha: str, planned_shas: dict[Path, str]) -> Path:
    basename = source_abs.name
    stem = source_abs.stem
    suffix = source_abs.suffix
    candidates = [basename]
    candidates.extend(f"{stem}-{source_sha[:length]}{suffix}" for length in (8, 12, 16, 64))

    for candidate in candidates:
        target_rel = subdir / candidate
        if target_available(cdn_root / target_rel, source_sha, planned_shas):
            return target_rel

    sequence = 2
    while True:
        target_rel = subdir / f"{stem}-{source_sha[:16]}-{sequence}{suffix}"
        if target_available(cdn_root / target_rel, source_sha, planned_shas):
            return target_rel
        sequence += 1


def encoded_url(base_url: str, target_rel: Path, suffix: str) -> str:
    encoded_path = "/".join(quote(part) for part in target_rel.parts)
    return f"{base_url.rstrip('/')}/{encoded_path}{suffix}"


class LocalImageCdnizer:
    def __init__(
        self,
        *,
        source_dir: Path,
        repo_root: Path,
        cdn_root: Path,
        cdn_base_url: str,
        cdn_subdir: Path,
        dry_run: bool,
        max_edge: int | None,
        tmp_dir: Path,
    ) -> None:
        self.source_dir = source_dir
        self.repo_root = repo_root
        self.cdn_root = cdn_root
        self.cdn_base_url = cdn_base_url
        self.cdn_subdir = cdn_subdir
        self.dry_run = dry_run
        self.max_edge = max_edge
        self.tmp_dir = tmp_dir
        self.prepared: dict[Path, tuple[Path, str]] = {}
        self.notes: dict[Path, str] = {}
        self.errors: list[str] = []
        self.planned_shas: dict[Path, str] = {}
        self.planned_sources: dict[Path, Path] = {}
        self.first_image_url: str | None = None
        self.first_image_alt: str | None = None

    def rewrite_body(self, body: str) -> str:
        in_fence = False
        rewritten_lines: list[str] = []

        for line in body.splitlines(keepends=True):
            if re.match(r"\s*(```|~~~)", line):
                in_fence = not in_fence
                rewritten_lines.append(line)
                continue

            if in_fence:
                rewritten_lines.append(line)
                continue

            line = MARKDOWN_IMAGE_RE.sub(self._rewrite_markdown_image, line)
            line = HTML_IMAGE_RE.sub(self._rewrite_html_image, line)
            rewritten_lines.append(line)

        if self.errors:
            details = "\n  - ".join(self.errors)
            raise ValueError(f"local image CDN conversion failed:\n  - {details}")

        return "".join(rewritten_lines)

    def _prepare_image(self, source_abs: Path) -> tuple[Path, str]:
        """Build the file to upload. Dedup uses its SHA so a rerun reuses an uploaded resized copy."""
        if source_abs not in self.prepared:
            path = source_abs
            notes: list[str] = []
            if self.max_edge:
                out = self.tmp_dir / f"{len(self.prepared)}-{source_abs.name}"
                note = resize_image(source_abs, out, self.max_edge)
                if note:
                    path = out
                    notes.append(note)
            size = path.stat().st_size
            if size > LARGE_IMAGE_BYTES:
                notes.append(f"{format_bytes(size)}, over 1 MB")
            if notes:
                self.notes[source_abs] = "; ".join(notes)
            self.prepared[source_abs] = (path, file_sha256(path))
        return self.prepared[source_abs]

    def note_for(self, target_rel: Path) -> str | None:
        return self.notes.get(self.planned_sources[target_rel])

    def copied_rel_paths(self) -> list[Path]:
        return sorted(self.planned_sources)

    def _rewrite_markdown_image(self, match: re.Match[str]) -> str:
        alt = match.group(1)
        raw_target = match.group(2)
        suffix = match.group(3)

        if raw_target.startswith("<") and raw_target.endswith(">"):
            ref = raw_target[1:-1]
            prefix = "<"
            postfix = ">"
        else:
            ref = raw_target
            prefix = ""
            postfix = ""

        url = self._url_for(ref, alt or None)
        if not url:
            return match.group(0)

        return f"![{alt}]({prefix}{url}{postfix}{suffix})"

    def _rewrite_html_image(self, match: re.Match[str]) -> str:
        url = self._url_for(match.group(3), None)
        if not url:
            return match.group(0)
        return f"{match.group(1)}{match.group(2)}{url}{match.group(4)}"

    def _url_for(self, ref: str, alt: str | None) -> str | None:
        if not local_image_reference(ref):
            return None

        try:
            source_abs, suffix = resolve_local_image(ref, self.source_dir, self.repo_root)
            prepared_abs, source_sha = self._prepare_image(source_abs)
            target_rel = available_target_rel(
                self.cdn_root, self.cdn_subdir, source_abs, source_sha, self.planned_shas
            )
            target_abs = self.cdn_root / target_rel
            self.planned_shas[target_abs] = source_sha
            self.planned_sources[target_rel] = source_abs
            if not self.dry_run and not target_abs.exists():
                target_abs.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(prepared_abs, target_abs)
            url = encoded_url(self.cdn_base_url, target_rel, suffix)
            if self.first_image_url is None:
                self.first_image_url = url
                self.first_image_alt = alt or source_abs.stem
            return url
        except ValueError as exc:
            self.errors.append(str(exc))
            return None


def slugify(value: str) -> str:
    slug = unicodedata.normalize("NFKC", value).strip()
    slug = FORBIDDEN_FILENAME_CHARS.sub("-", slug)
    slug = re.sub(r"\s+", "_", slug)
    slug = re.sub(r"-{2,}", "-", slug)
    slug = re.sub(r"_{2,}", "_", slug)
    slug = slug.strip(" ._-")
    return slug or "post"


def strip_front_matter(content: str) -> str:
    return FRONT_MATTER_RE.sub("", content, count=1)


def build_front_matter(args: argparse.Namespace, tags: list[str]) -> str:
    lines = [
        "---",
        "layout: post",
        f"title: {yaml_quote(args.title)}",
    ]

    if args.subheading is not None:
        lines.append(f"subheading: {yaml_quote(args.subheading)}")

    lines.extend(
        [
            "author: Daeun",
            f"categories: {args.category}",
            f"date: {args.date} 00:00:00 +0900",
        ]
    )

    if args.description:
        lines.append(f"description: {yaml_quote(args.description)}")
    if args.banner:
        lines.append(f"banner: {yaml_quote(args.banner)}")
    if args.image_path or args.image_alt:
        if not args.image_path or not args.image_alt:
            raise ValueError("image metadata requires both --image-path and --image-alt")
        lines.extend(
            [
                "image:",
                f"  path: {yaml_quote(args.image_path)}",
                f"  alt: {yaml_quote(args.image_alt)}",
            ]
        )
    if tags:
        lines.append(f"tags: {' '.join(tags)}")

    lines.append("---")
    return "\n".join(lines)


def default_date() -> str:
    return datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a DaeunWorld Jekyll post from an approved Markdown draft."
    )
    parser.add_argument("source", help="Markdown draft path")
    parser.add_argument("--repo-root", default=".", help="DaeunWorld repository root")
    parser.add_argument("--category", required=True, help="_posts category directory")
    parser.add_argument("--title", required=True, help="Approved post title")
    parser.add_argument("--subheading", help="Approved post subtitle")
    parser.add_argument("--description", help="Approved SEO description")
    parser.add_argument("--tags", action="append", default=[], help="Whitespace-separated tags")
    parser.add_argument("--date", default=default_date(), help="Publication date, YYYY-MM-DD")
    parser.add_argument("--slug", help="Approved filename slug; defaults to title")
    parser.add_argument("--banner", help="Approved banner URL")
    parser.add_argument("--image-path", help="Approved SEO/social image URL")
    parser.add_argument("--image-alt", help="Approved image alt text")
    parser.add_argument(
        "--cdnize-local-images",
        action="store_true",
        help="Copy local Markdown/HTML images to the CDN repo and rewrite them to CDN URLs",
    )
    parser.add_argument("--cdn-root", default=DEFAULT_CDN_ROOT, help="Local CDN repository root")
    parser.add_argument("--cdn-base-url", default=DEFAULT_CDN_BASE_URL, help="CDN URL prefix")
    parser.add_argument(
        "--max-edge",
        type=int,
        default=DEFAULT_MAX_EDGE,
        help=f"Shrink PNG/JPEG whose longest side exceeds this many pixels (default {DEFAULT_MAX_EDGE})",
    )
    parser.add_argument(
        "--no-resize",
        dest="max_edge",
        action="store_const",
        const=None,
        help="Copy images at original size",
    )
    parser.add_argument("--force", action="store_true", help="Overwrite an existing output file")
    parser.add_argument("--dry-run", action="store_true", help="Print target path and content")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    repo_root = Path(args.repo_root).expanduser().resolve()
    source = Path(args.source).expanduser()
    if not source.is_absolute():
        source = (repo_root / source).resolve()

    if not source.is_file():
        print(f"error: source file does not exist: {source}", file=sys.stderr)
        return 1

    try:
        args.category = normalize_category(args.category)
        datetime.strptime(args.date, "%Y-%m-%d")
        tags = split_tags(args.tags)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    raw_body = source.read_text(encoding="utf-8")
    body = strip_front_matter(raw_body).lstrip("\n")
    if body and not body.endswith("\n"):
        body += "\n"

    slug = slugify(args.slug or args.title)
    post_basename = f"{args.date}-{slug}"
    output = repo_root / "_posts" / args.category / f"{args.date}-{slug}.md"

    copied_cdn_paths: list[Path] = []
    cdn_notes: dict[Path, str] = {}
    if args.cdnize_local_images:
        # 축소본은 rewrite_body 안에서 CDN으로 복사되므로 임시 폴더는 그동안만 필요하다.
        with tempfile.TemporaryDirectory(prefix="cdnize-images-") as tmp_dir:
            cdnizer = LocalImageCdnizer(
                source_dir=source.parent,
                repo_root=repo_root,
                cdn_root=Path(args.cdn_root).expanduser().resolve(),
                cdn_base_url=args.cdn_base_url,
                cdn_subdir=Path(args.category) / post_basename,
                dry_run=args.dry_run,
                max_edge=args.max_edge,
                tmp_dir=Path(tmp_dir),
            )
            try:
                body = cdnizer.rewrite_body(body)
            except ValueError as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 1
        copied_cdn_paths = cdnizer.copied_rel_paths()
        cdn_notes = {path: note for path in copied_cdn_paths if (note := cdnizer.note_for(path))}
        if cdnizer.first_image_url and not args.image_path and not args.image_alt:
            args.image_path = cdnizer.first_image_url
            args.image_alt = cdnizer.first_image_alt or "Post image"

    try:
        front_matter = build_front_matter(args, tags)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    post_content = f"{front_matter}\n\n{body}"

    if output.exists() and not args.force:
        print(f"error: output already exists: {output}", file=sys.stderr)
        return 1

    if args.dry_run:
        print(f"Would write: {output.relative_to(repo_root)}")
        for target_rel in copied_cdn_paths:
            note = f" ({cdn_notes[target_rel]})" if target_rel in cdn_notes else ""
            print(f"Would copy CDN image: {target_rel}{note}")
        print()
        print(post_content, end="")
        return 0

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(post_content, encoding="utf-8")
    for target_rel in copied_cdn_paths:
        note = f" ({cdn_notes[target_rel]})" if target_rel in cdn_notes else ""
        print(f"CDN image {target_rel}{note}")
    print(f"Wrote {output.relative_to(repo_root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
