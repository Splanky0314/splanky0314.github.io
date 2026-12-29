#!/usr/bin/env python3
"""md2post 흐름을 AI 없이 터미널에서 실행한다.

- `_posts/` 밖의 초안: 메타데이터를 묻고, 미리보기 후 승인하면 글을 저장하며 로컬 이미지를 CDN 저장소로 복사한다.
- `_posts/` 안의 글: 메타데이터는 그대로 두고 로컬 이미지만 CDN URL로 바꾼다.
- 이후 선택적으로 CDN 저장소를 commit/push하고, 이미지가 열릴 때까지 기다린다.

블로그 저장소의 commit/push는 하지 않는다. 그건 ./push.sh 몫이다.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HELPER_DIR = REPO_ROOT / ".agents/skills/daeunworld-post-importer/scripts"
CDNIZE_RB = REPO_ROOT / "scripts/cdnize_post_images.rb"
CDN_ROOT = Path(os.environ.get("DAEUNWORLD_CDN_DIR", "/Users/daeunkim/Dev/DaeunWorld-CDN"))
CDN_ORIGIN_RE = re.compile(r"github\.com[:/][Ss]planky0314/CDN(\.git)?$")
DESCRIPTION_MAX = 140

sys.dont_write_bytecode = True
sys.path.insert(0, str(HELPER_DIR))
import check_cdn_images  # noqa: E402
import create_post  # noqa: E402


# ---------- 입력 ----------

class Prompter:
    def __init__(self, assume_yes: bool) -> None:
        self.assume_yes = assume_yes

    def _input(self, prompt: str) -> str | None:
        if self.assume_yes:
            print(prompt)
            return None
        try:
            return input(prompt)
        except EOFError:
            # 입력이 끝났으면 이후 질문도 답할 수 없으므로 기본값 모드로 바꾼다.
            print()
            self.assume_yes = True
            return None

    def ask(self, label: str, default: str = "", required: bool = False) -> str:
        """빈 입력은 기본값을 쓰고, '-'는 값을 비운다."""
        while True:
            shown = f" [{default}]" if default else ""
            answer = self._input(f"{label}{shown}: ")
            if answer is None or answer.strip() == "":
                value = default
            elif answer.strip() == "-":
                value = ""
            else:
                value = answer.strip()
            if value or not required:
                return value
            if self.assume_yes:
                raise SystemExit(f"error: {label} 값이 필요합니다. 옵션으로 지정하세요.")
            print("  값이 필요합니다.")

    def confirm(self, question: str, default: bool = False) -> bool:
        hint = "Y/n" if default else "y/N"
        answer = self._input(f"{question} [{hint}]: ")
        if answer is None or answer.strip() == "":
            return default
        return answer.strip().lower() in {"y", "yes", "ㅛ"}


# ---------- 초안 분석 ----------

def parse_front_matter(content: str) -> dict[str, str]:
    """초안의 front matter에서 평평한 key: value와 '- item' 목록만 읽는다. 힌트 용도라 YAML 전체를 다루지 않는다."""
    match = create_post.FRONT_MATTER_RE.match(content)
    if not match:
        return {}

    values: dict[str, str] = {}
    current: str | None = None
    for line in match.group(0).splitlines()[1:-1]:
        if item := re.match(r"^\s*-\s+(.+?)\s*$", line):
            if current:
                values[current] = f"{values.get(current, '')} {unquote(item.group(1))}".strip()
            continue
        if pair := re.match(r"^([A-Za-z_]+):\s*(.*?)\s*$", line):
            current = pair.group(1)
            raw = pair.group(2)
            if raw.startswith("[") and raw.endswith("]"):
                raw = " ".join(unquote(part.strip()) for part in raw[1:-1].split(",") if part.strip())
            values[current] = unquote(raw)
        else:
            current = None
    return values


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def first_heading(body: str) -> str:
    for line in prose_lines(body):
        if match := re.match(r"^#\s+(.+?)\s*#*\s*$", line):
            return match.group(1)
    return ""


def prose_lines(body: str):
    in_fence = False
    for line in body.splitlines():
        if re.match(r"\s*(```|~~~)", line):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield line


def guess_description(body: str) -> str:
    """첫 일반 문단을 설명 초안으로 쓴다. 제목, 목록, 이미지, 인용, HTML 줄은 건너뛴다."""
    paragraph: list[str] = []
    for line in prose_lines(body):
        stripped = line.strip()
        if not stripped:
            if paragraph:
                break
            continue
        if re.match(r"^(#|[-*+]\s|\d+\.\s|>|<|!\[|\||---)", stripped):
            if paragraph:
                break
            continue
        paragraph.append(stripped)

    text = " ".join(paragraph)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`~]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > DESCRIPTION_MAX:
        text = text[: DESCRIPTION_MAX - 1].rstrip() + "…"
    return text


def split_dated_stem(stem: str) -> tuple[str, str]:
    match = re.match(r"^(\d{4}-\d{2}-\d{2})-(.+)$", stem)
    return (match.group(1), match.group(2)) if match else ("", stem)


def categories() -> list[str]:
    return sorted(p.name for p in (REPO_ROOT / "_posts").iterdir() if p.is_dir() and not p.name.startswith("."))


def valid_date(value: str) -> bool:
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


# ---------- 메타데이터 수집 ----------

def choose_category(prompter: Prompter, default: str) -> str:
    known = categories()
    print("\n카테고리:")
    for index, name in enumerate(known, 1):
        print(f"  {index:2}. {name}")
    while True:
        answer = prompter.ask("카테고리 (번호 또는 이름)", default, required=True)
        if answer.isdigit() and 1 <= int(answer) <= len(known):
            return known[int(answer) - 1]
        try:
            category = create_post.normalize_category(answer)
        except ValueError as exc:
            print(f"  {exc}")
            continue
        if category in known or prompter.confirm(f"  '{category}'는 새 카테고리입니다. 만들까요?"):
            return category


def gather_metadata(prompter: Prompter, source: Path, args: argparse.Namespace) -> dict[str, str]:
    content = source.read_text(encoding="utf-8")
    fm = parse_front_matter(content)
    body = create_post.strip_front_matter(content)
    file_date, file_slug = split_dated_stem(source.stem)

    fm_category = fm.get("categories", "").split()
    category_default = args.category or (fm_category[0] if fm_category else "")
    if not category_default and source.parent.name in categories():
        category_default = source.parent.name

    fm_date = fm.get("date", "")[:10]
    date_default = args.date or (fm_date if valid_date(fm_date) else "") or file_date or create_post.default_date()

    print(f"\n초안: {source}")
    print("빈 입력은 [기본값]을 쓰고, '-'를 입력하면 값을 비웁니다.\n")

    meta: dict[str, str] = {}
    meta["title"] = prompter.ask("제목", args.title or fm.get("title") or first_heading(body) or file_slug, required=True)
    meta["subheading"] = prompter.ask("부제", args.subheading if args.subheading is not None else fm.get("subheading", ""))
    meta["category"] = args.category if (args.category and prompter.assume_yes) else choose_category(prompter, category_default)
    while True:
        meta["date"] = prompter.ask("날짜 (YYYY-MM-DD)", date_default, required=True)
        if valid_date(meta["date"]):
            break
        print("  YYYY-MM-DD 형식이어야 합니다.")
        date_default = ""
    meta["slug"] = create_post.slugify(prompter.ask("파일명 slug", args.slug or file_slug or meta["title"], required=True))
    meta["description"] = prompter.ask("설명", args.description or fm.get("description") or guess_description(body))
    meta["tags"] = " ".join(create_post.split_tags([prompter.ask("태그 (공백 구분)", args.tags or fm.get("tags", ""))]))
    meta["banner"] = prompter.ask("배너 (URL 또는 초안 기준 경로)", args.banner or fm.get("banner", ""))
    return meta


# ---------- 저장 ----------

def run_create_post(argv: list[str]) -> tuple[int, str]:
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = create_post.main(argv)
    return code, buffer.getvalue()


def print_preview(output: str) -> None:
    """dry-run 출력에서 계획과 front matter만 보여 주고 본문은 줄 수로 줄인다."""
    lines = output.splitlines()
    dashes = [i for i, line in enumerate(lines) if line == "---"]
    if len(dashes) < 2:
        print(output)
        return
    print("\n".join(lines[: dashes[1] + 1]))
    print(f"(본문 {len(lines) - dashes[1] - 1}줄 생략)")


def import_draft(prompter: Prompter, source: Path, args: argparse.Namespace) -> Path | None:
    meta = gather_metadata(prompter, source, args)
    output = REPO_ROOT / "_posts" / meta["category"] / f"{meta['date']}-{meta['slug']}.md"

    banner = meta["banner"]
    banner_is_local = bool(banner) and create_post.local_image_reference(banner) and not banner.startswith("/")
    if banner_is_local:
        try:
            banner_abs, suffix = create_post.resolve_local_image(banner, source.parent, REPO_ROOT)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return None
        # 저장 후 cdnize_post_images.rb가 글 위치 기준으로 찾을 수 있게 상대 경로로 바꾼다.
        banner = os.path.relpath(banner_abs, output.parent) + suffix

    argv = [
        str(source),
        "--repo-root", str(REPO_ROOT),
        "--category", meta["category"],
        "--title", meta["title"],
        "--date", meta["date"],
        "--slug", meta["slug"],
        "--cdnize-local-images",
        "--cdn-root", str(CDN_ROOT),
    ]
    if meta["subheading"]:
        argv += ["--subheading", meta["subheading"]]
    if meta["description"]:
        argv += ["--description", meta["description"]]
    if meta["tags"]:
        argv += ["--tags", meta["tags"]]
    if banner:
        argv += ["--banner", banner]
    if args.no_resize:
        argv.append("--no-resize")

    force = False
    if output.exists():
        if not prompter.confirm(f"\n{output.relative_to(REPO_ROOT)}이(가) 이미 있습니다. 덮어쓸까요?"):
            return None
        force = True
        argv.append("--force")

    code, preview = run_create_post(argv + ["--dry-run"])
    if code != 0:
        return None
    print("\n========== 미리보기 ==========")
    print_preview(preview)
    if banner_is_local:
        print(f"배너 {meta['banner']}도 저장 후 CDN으로 복사됩니다. (위 banner 값은 임시 상대 경로)")
    print("==============================")

    if not prompter.confirm("\n이대로 저장할까요?", default=prompter.assume_yes and not force):
        print("저장하지 않았습니다.")
        return None

    code, result = run_create_post(argv)
    print(result, end="")
    if code != 0:
        return None
    if banner_is_local and not run_cdnize(output, dry_run=False):
        return None
    return output


# ---------- 기존 글의 이미지 변환 ----------

def run_cdnize(post: Path, dry_run: bool) -> bool | None:
    """cdnize_post_images.rb를 실행한다. 실패하면 False, 바꿀 것이 없으면 None을 돌려준다."""
    with tempfile.NamedTemporaryFile() as changed:
        cmd = [
            "ruby", str(CDNIZE_RB),
            "--repo-root", str(REPO_ROOT),
            "--cdn-root", str(CDN_ROOT),
            "--post-paths-out", changed.name,
        ]
        if dry_run:
            cmd.append("--dry-run")
        cmd.append(str(post.relative_to(REPO_ROOT)))
        sys.stdout.flush()
        if subprocess.run(cmd).returncode != 0:
            return False
        return True if Path(changed.name).read_bytes() else None


def cdnize_existing(prompter: Prompter, post: Path) -> Path | None:
    print(f"\n이미 _posts에 있는 글입니다. 메타데이터는 두고 로컬 이미지만 변환합니다: {post.relative_to(REPO_ROOT)}\n")
    planned = run_cdnize(post, dry_run=True)
    if planned is False:
        return None
    if planned is None:
        return post
    if not prompter.confirm("\n이대로 이미지를 CDN 저장소로 복사하고 링크를 바꿀까요?", default=prompter.assume_yes):
        print("변환하지 않았습니다.")
        return None
    return post if run_cdnize(post, dry_run=False) else None


# ---------- CDN push와 확인 ----------

def git_cdn(*cmd: str, capture: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(CDN_ROOT), *cmd], capture_output=capture, text=True, check=True)


def pending_cdn_files(post: Path) -> list[str]:
    subdir = f"{post.parent.name}/{post.stem}"
    output = git_cdn("status", "--porcelain", "-z", "--untracked-files=all", "--", subdir, capture=True).stdout
    paths = [entry[3:] for entry in output.split("\0") if entry]
    return [path for path in paths if not path.endswith(".DS_Store")]


def ensure_cdn_repo() -> str | None:
    """push.sh와 같은 조건을 확인한다. 문제가 있으면 이유를 돌려준다."""
    origin = git_cdn("remote", "get-url", "origin", capture=True).stdout.strip()
    if not CDN_ORIGIN_RE.search(origin):
        return f"예상과 다른 CDN origin입니다: {origin}"
    branch = git_cdn("branch", "--show-current", capture=True).stdout.strip()
    if branch != "main":
        return f"CDN 저장소가 main이 아니라 {branch} 브랜치에 있습니다."
    if git_cdn("diff", "--cached", "--name-only", capture=True).stdout.strip():
        return "CDN 저장소에 이미 stage된 변경이 있습니다."
    return None


def push_cdn(prompter: Prompter, post: Path, want_push: bool) -> bool | None:
    """push했거나 할 것이 없으면 True, 사용자가 건너뛰면 None, 실패하면 False."""
    files = pending_cdn_files(post)
    if not files:
        return True

    print("\nCDN 저장소에 아직 push하지 않은 이미지:")
    for path in files:
        print(f"  {path}")
    if not want_push and not prompter.confirm(f"{CDN_ROOT} (main)에 commit하고 push할까요?"):
        print("CDN을 push하지 않았습니다. 이미지는 push 전까지 깨져 보입니다. (./push.sh도 stage된 글의 이미지를 처리합니다.)")
        return None

    if problem := ensure_cdn_repo():
        print(f"error: {problem}", file=sys.stderr)
        return False
    try:
        git_cdn("pull", "--rebase", "--autostash", "origin", "main")
        git_cdn("add", "--", *files)
        git_cdn("commit", "-m", f"assets: add images for {post.stem}")
        git_cdn("push", "origin", "main")
    except subprocess.CalledProcessError as exc:
        print(f"error: CDN git 명령이 실패했습니다: {' '.join(exc.cmd)}", file=sys.stderr)
        return False
    return True


# ---------- 진입점 ----------

def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Markdown 초안을 DaeunWorld 글로 만들고 로컬 이미지를 CDN으로 옮긴다 (AI 없는 md2post)."
    )
    parser.add_argument("source", help="초안 Markdown 경로, 또는 이미지를 변환할 _posts/ 안의 글")
    parser.add_argument("--title")
    parser.add_argument("--subheading")
    parser.add_argument("--category")
    parser.add_argument("--date", help="YYYY-MM-DD")
    parser.add_argument("--slug")
    parser.add_argument("--description")
    parser.add_argument("--tags", help="공백으로 구분한 태그")
    parser.add_argument("--banner")
    parser.add_argument("-y", "--yes", action="store_true", help="묻지 않고 기본값과 옵션 값으로 진행 (CDN push는 제외)")
    parser.add_argument("--push", action="store_true", help="묻지 않고 CDN 저장소를 commit/push")
    parser.add_argument("--no-resize", action="store_true", help="이미지를 원본 크기로 복사")
    parser.add_argument("--timeout", type=int, default=300, help="CDN 이미지가 열릴 때까지 기다릴 초 (기본 300)")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    prompter = Prompter(args.yes)
    source = Path(args.source).expanduser().resolve()
    if not source.is_file():
        print(f"error: 파일이 없습니다: {source}", file=sys.stderr)
        return 1

    if not CDN_ROOT.is_dir():
        print(f"error: CDN 저장소가 없습니다: {CDN_ROOT} (DAEUNWORLD_CDN_DIR로 바꿀 수 있습니다)", file=sys.stderr)
        return 1

    posts_dir = REPO_ROOT / "_posts"
    if source.is_relative_to(posts_dir):
        post = cdnize_existing(prompter, source)
    else:
        post = import_draft(prompter, source, args)
    if post is None:
        return 1

    pushed = push_cdn(prompter, post, args.push)
    if pushed is False:
        return 1
    rel = post.relative_to(REPO_ROOT)
    if pushed is None:
        print(f"\n저장했습니다: {rel}")
        return 0

    print("\n== CDN 이미지 확인 ==")
    if check_cdn_images.main([str(post), "--timeout", str(args.timeout)]) != 0:
        print("gh api repos/splanky0314/CDN/pages/builds/latest 로 배포 상태를 확인하세요.")
        return 1

    print(f"\n완료: {rel}")
    print(f"게시하려면: git add '{rel}' && ./push.sh")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        print("\n중단했습니다.")
        raise SystemExit(130)
