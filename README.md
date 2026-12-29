# Daeun World

개발하면서 만난 문제와 프로젝트, 배운 것을 기록하는 김다은(splanky0314)의 개인 블로그입니다.

**[daeunworld.xyz](https://daeunworld.xyz)** · [소개](https://daeunworld.xyz/info/info.html) · [카테고리](https://daeunworld.xyz/categories.html) · [RSS](https://daeunworld.xyz/feed.xml)

[![분홍색 꽃 두 송이와 빨간 웃는 표정이 있는 Daeun World의 선인장 사진](assets/images/social/daeun-world.jpg)](https://daeunworld.xyz)

## 로컬 실행

Ruby 버전은 [`.ruby-version`](.ruby-version)을 따른다.

```bash
bundle install
bundle exec jekyll serve
```

<http://localhost:4000>에서 확인한다. `_config.yml`을 수정하면 서버를 다시 시작한다.

## 글 작성

글은 `_posts/<category>/YYYY-MM-DD-title.md`에 저장한다. `_posts/hidden/`의 글은 빌드에서 제외한다.

front matter 형식은 다음과 같다.

```yaml
---
layout: post
title: "글 제목"
subheading: "선택 사항"
author: Daeun
categories: CategoryName
description: "본문 내용을 근거로 작성한 1~2문장 요약"
image:
  path: "https://daeunworld.xyz/CDN/CategoryName/YYYY-MM-DD-title/cover.jpg"
  alt: "대표 이미지 설명"
banner: "https://example.com/banner.jpg"
tags: tag1 tag2
---
```

## 초안 변환

`md2post`는 Markdown 초안을 front matter 형식의 글로 변환한다. 초안의 로컬 이미지는 CDN 저장소에 복사한다.

```bash
./md2post 초안.md
```

| 옵션 | 동작 |
| --- | --- |
| `-y` | 입력 없이 기본값과 옵션 값으로 저장, CDN push는 제외 |
| `--push` | 확인 없이 CDN 저장소 커밋 및 push |

나머지 옵션은 `./md2post -h`로 확인한다.

## 게시

게시할 글을 stage하고 `push.sh`를 실행한다.

```bash
git add _posts/<category>/YYYY-MM-DD-title.md
./push.sh "커밋 메시지"
```

커밋 메시지를 생략하면 실행 시각으로 커밋한다. `push.sh`는 확인 없이 CDN 저장소, 블로그 저장소 순서로 push한다. CDN 이미지 URL이 200을 반환해야 블로그 저장소를 커밋한다.

예전 글 일부는 `CDN@<commit>/...` 고정 URL을 사용한다. URL에서 `@<commit>`을 제거하면 404가 발생하기 때문에 URL을 그대로 유지한다. CDN 파일을 삭제하기 전에 공개 글의 참조를 확인한다.

## 빌드 점검

빌드 결과의 이미지, 내부 링크, 검색 메타데이터를 점검하는 명령은 다음과 같다.

```bash
bundle exec jekyll build --destination /tmp/daeunworld-build
python3 scripts/audit_site.py /tmp/daeunworld-build --check-remote --output /tmp/daeunworld-seo.json
```

`https://daeunworld.xyz/CDN/...` 이미지는 정상이어도 `missing_image`로 표시된다. 이때 종료 코드는 1이다. `missing_image` 항목만 남으면 표시된 URL에 직접 접속해 확인한다.

## 라이선스

[jekyll-theme-yat](https://github.com/jeffreytse/jekyll-theme-yat)을 바탕으로 수정했다. 테마 원본은 MIT License를 따른다. 자세한 내용은 [LICENSE.txt](LICENSE.txt)에 있다.
