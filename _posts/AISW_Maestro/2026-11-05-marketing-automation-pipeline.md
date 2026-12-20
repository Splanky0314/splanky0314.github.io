---
layout: post
title: "[마케팅 자동화 파이프라인] 글로벌 마케팅 채널 8개를 효율적으로!"
subheading: "Claude Code 스킬과 Codex로 번역, 예약 게시, 블로그 초안을 자동화한 기록"
author: Daeun
categories: AISW_Maestro
date: 2026-11-05 00:00:00 +0900
description: "버디버드의 마케팅 반복 작업을 Claude Code 스킬 2개로 자동화한 기록입니다. 플랫폼 API 없이 마케팅 전용 크롬 프로필을 Claude in Chrome으로 조작하고, 사람은 릴스 제작과 미리보기 승인만 맡습니다. 2026-11-05 기준 릴스 33개로 채널별 게시물 70건을 입력했습니다."
banner: "https://daeunworld.xyz/CDN/AISW_Maestro/AISW_Maestro_background.png"
image:
  path: "https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/reels-subtitle-example.jpg"
  alt: "한국어 원본 릴스와 영어, 일본어 자막 버전 비교"
tags: AISW마에스트로 17기 2026년 서울센터 버디버드 다희혁 마케팅자동화 ClaudeCode Codex ClaudeInChrome 릴스 번역 OCR
---
버디버드는 **국내, 글로벌 시장에 8개 마케팅 창구**를 운영하고 있다. 


| 채널        | 계정                      | 대상           | 언어      |
| --------- | ----------------------- | ------------ | ------- |
| Instagram | 버디버드 공식 `buddybird.xyz` | 국내 중심, 해외 일부 | 한국어     |
| Instagram | 김공룡 `king_gongryong`    | 국내           | 한국어     |
| Threads   | 버디버드 공식 `buddybird.xyz` | 국내 중심, 해외 일부 | 한국어     |
| Threads   | 김공룡 `king_gongryong`    | 국내           | 한국어     |
| YouTube   | 버디버드 BuddyBird          | 국내, 해외       | 한국어, 영어 |
| TikTok    | 김공룡 `@.dinobird.kim`    | 해외           | 영어      |
| X         | `@buddybird_app`        | 일본           | 일본어     |
| 네이버 블로그   | `buddybird_official`    | 국내           | 한국어     |




**사람 혼자 이 모든 창구에 콘텐츠를 입력하는 것은.... 매우 비효율적이다.** 



> 초반에는 마케팅 창구가 적어 사람 혼자 작업이 가능했으나, 지금 규모에서는 이야기가 다르다. 



버디버드의 마케팅 자동화 파이프라인은 이러한 이유에서 개발되었다.



---



## 마케팅 자동화  파이프라인

한국어 릴스 or 포스트 1개를 사람이 제작하면, AI가 영어, 일본어 자막 버전으로 만들어 6개 채널에 게시하는 구조이다.



이 `릴스 포스트 번역 및 게시 작업`과 `블로그 게시물 초안 작성`을 Claude Code 스킬 2개로 자동화했다.  

## 요약


| 스킬                           | 하는 일                    | 사람 담당      |
| ---------------------------- | ----------------------- | ---------- |
| `/reels-translate-broadcast` | 릴스 자막 번역, 합성, 채널별 예약 게시 | 첫 릴스 제작    |
| `/naverblog-draft`           | 키워드 선정, 네이버 블로그 초안 임시저장 | 최종 검토 및 게시 |


![최종발표 부록: 마케팅 자동화 AI 프로세스](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/final-ppt-appendix.png)

그림 1. 최종발표 부록 슬라이드



---



## 0. 용어 정리

- 마케팅 크롬 프로필: 운영 채널 계정에만 로그인한 전용 크롬 프로필 (팀 구글 계정 [joynnovate@gmail.com](mailto:joynnovate@gmail.com))
- 실행 상태: 명령 1회의 단계별 진행 기록. `shared/runs/<실행ID>.json`에 저장
- 콘텐츠 기록: 콘텐츠별, 언어별, 채널별 게시 상태를 기록한 `contents.csv`
- 글감 기록: 블로그 글감별 작성 상태와 발행 상태를 기록한 `keywords.csv`



---



## 1. 전체 구조

> 플랫폼 API 대신 마케팅 크롬 프로필의 화면을 Claude in Chrome으로 조작한다.

- 이유: 채널 6개의 업로드를 한 가지 방식으로 통일
  - 네이버 검색광고 API와 데이터랩 API는 사업자 등록이 필요해 팀 공용 계정으로 발급 불가


| 도구             | 담당                                     |
| -------------- | -------------------------------------- |
| Claude Code 스킬 | - 전체 진행<br>- 크롬 화면 조작<br>- 사람에게 확인 요청  |
| `claude -p`    | - 자막 번역<br>- 게시글, 블로그 글 작성 |
| Codex          | - 영상 분석<br>- 자막 합성<br>- 이미지 생성         |


- 사람 확인 단계: 외부 공개 직전 2개
  - 릴스: 미리보기 승인 후 AI가 예약 버튼 클릭
  - 블로그: AI는 게시글 임시저장까지, 발행은 사람
- 비밀번호: 크롬 비밀번호 관리자나 iCloud 키체인에만 저장. 
  - AI는 보거나 입력하지 않음

---



## 2. 릴스 번역 송출 `/reels-translate-broadcast` 

![다국어 릴스 자동 게시 파이프라인](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/reels-pipeline.png)

그림 2. `/reels-translate-broadcast` 처리 단계

### 2.1 자막 인식

CapCut은 자막을 SRT로 내보내지 못한다. 따라서 영상 화면의 한국어 자막을 직접 인식한다.

1. 0.5초 간격으로 프레임 추출
2. Apple Vision OCR로 글자와 위치 인식
3. 동시에 나타나는 줄을 자막 블록 1개로 통합
4. Whisper(mlx) 받아쓰기는 대조용으로만 사용

![0.5초 간격으로 추출한 프레임](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/frame-overview.jpg)

그림 3. 원본 분석 단계의 프레임 개요

- 신문지, 세탁기 라벨처럼 자막이 아닌 글자는 스크립트가 표시하고, `claude -p`가 프레임을 보고 제외



### 2.2 자막 합성

- 번역 단위: 자막 블록. 한 줄씩 번역하면 문장 의미가 달라질 수 있기 때문
- 용어집: `김공룡` → `Dino`, `ディノ`
- 위치: 장면마다 한국어 자막 상자 바로 아래
- 폰트: Codex가 원본 자막 분위기를 스타일 클래스로 분류하고, 클래스별 영문, 일문 폰트로 합성
- HDR 원본: HEVC 10비트로 인코딩해 색 정보 유지

![원본, 영어, 일본어 자막 버전과 게시 채널](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/reels-subtitle-example.jpg)

그림 4. 원본과 언어별 자막 버전, 게시 채널



### 2.3 자동 검증

자동 검증 5개 항목을 모두 충족한 영상만 사람에게 전달한다.


| 항목    | 기준                    |
| ----- | --------------------- |
| 해상도   | 원본과 동일                |
| 재생 길이 | 원본과 차이 0.15초 미만       |
| 디코딩   | 전체 디코딩 오류 0건          |
| 오디오   | 원본과 오디오 패킷 SHA-256 일치 |
| 가독성   | 한국어 자막과 겹침, 화면 잘림 없음  |


![자막별 원본과 결과 프레임 대조표](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/subtitle-compare.jpg)

그림 5. 사람이 검수하는 프레임 대조표. 파란 상자가 해당 장면의 번역 자막



### 2.4 예약 게시

사람이 승인하면 Claude Code가 채널별 업로드 화면에 영상, 게시글, 예약 시각을 입력한다.
입력을 마치면 예약 버튼을 누른다.


| 언어  | 채널                                    |
| --- | ------------------------------------- |
| 한국어 | Instagram 릴스와 Threads, YouTube Shorts |
| 영어  | TikTok, YouTube Shorts                |
| 일본어 | X                                     |


- 예약 직후: 채널 화면에서 결과 확인 후 콘텐츠 대장에 `예약됨` 기록
- 다음 실행: 공개 시각이 지난 예약의 공개 여부 확인
- 결과 불명확: 버튼 재클릭 금지, 예약 목록부터 확인



---



## 3. 블로그 게시글 작성 및 임시저장 `/naverblog-draft`

크롬에서 네이버 데이터랩 검색어 트렌드 화면을 조회해 키워드 점수를 계산한다.

```
점수 = 상대 검색량 × 앱 관련도 × (1 − 중복 감점)
```

- 상대 검색량: 매 조회 첫 키워드를 `앵무새`로 고정하고 `앵무새` = 100 기준으로 환산
  - 데이터랩은 한 번에 키워드 5개만, 그 안의 상대값만 제공
- 앱 관련도: 말 가르치기 1.0, 행동과 교감 0.6, 그 외 0.3
- 중복 감점: 최근 30일 안에 같은 대표 키워드로 작성한 글이 있으면 0.5



이전 대화 맥락이 없는 새 에이전트가 상위 후보 5개의 승인 여부를 후보와 근거만 보고 정한다.
첫 실행에서는 5개 중 3개를 승인했고, 최고 점수 후보로 초안을 작성했다.

1. 수의학 자료 출처 수집
2. 초안 작성
3. Codex로 표지와 정보 카드 생성
4. 스마트에디터에 입력 후 임시저장
5. 저장한 초안을 다시 열어 제목, 본문, 이미지, 링크 대조

![자동 생성한 블로그 표지 이미지](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/naverblog-cover.jpg)

그림 6. Codex가 생성한 블로그 표지

![스마트에디터 임시저장 목록](https://daeunworld.xyz/CDN/AISW_Maestro/2026-11-05-marketing-automation-pipeline/naverblog-saved-draft.png)

그림 7. 스마트에디터 임시저장 목록

- 발행 확인: 다음 실행 때 블로그의 발행 글, 예약 글 목록을 글감 대장과 대조해 자동 갱신



---



## 4. 운영 결과


| 항목           | 결과              |
| ------------ | --------------- |
| 영상 1개 작업 시간  | 1시간 → 결과물 검토 5분 |
| 자막 버전을 만든 릴스 | 33개             |
| 채널별 게시물 입력   | 70건             |
| 공개           | 37건             |
| 예약           | 30건             |


- 집계 기준일: 2026-11-05
- 자동화 이전: 2026-10-20 ~ 22에 Claude in Chrome에 대화로 하나씩 지시해 YouTube Shorts 27개 예약
  - 이때 반복한 절차를 설계 문서로 작성하고, 스킬이 설계 문서를 읽도록 구성
- 결과 채널: [YouTube 버디버드](https://www.youtube.com/@%EB%B2%84%EB%94%94%EB%B2%84%EB%93%9CBuddyBird), [TikTok @.dinobird.kim](https://www.tiktok.com/@.dinobird.kim), [X @buddybird_app](https://x.com/buddybird_app), [네이버 블로그](https://blog.naver.com/buddybird_official)