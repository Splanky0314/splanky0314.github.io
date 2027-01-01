---
layout: post
title: "[우리 가족 Home Assistant 🏠 코코를 소개합니다!] RaspberryPi, Hermes, 음성인식, TTS, 카톡 챗봇, "
subheading: "거실 모니터 화면, 카카오톡 챗봇, 거실 음성 비서를 가족 4명이 함께 쓴다"
author: Daeun
categories: Projects
date: 2027-01-01 00:00:00 +0900
description: "라즈베리파이로 거실 모니터 화면, 카카오톡 챗봇, 음성 비서 기능을 제공. 가족용 홈 어시스턴트 코코의 목적, 하드웨어, 구성, 기능 전체를 다룹니다."
banner:
image:
  path: "https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/living-room.jpg"
  alt: "거실 카운터 위의 코코 모니터"
tags: 코코 홈어시스턴트 라즈베리파이 RaspberryPi 사이드프로젝트 HermesAgent 카카오톡 음성비서 ReSpeaker
---
코코는 `라즈베리파이 5`로 거실 모니터 화면, API 서버, Hermes Agent를 사용하는 **저희 가족 용 홈 어시스턴트**입니다. 🏠

**저희 집 귀욤깜찍 앵무새 '코코'**의 이름을 땄습니다 ㅎ



![음성으로 부탁하는 중](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/briefing-voice.jpg)

거실 모니터 화면의 모습입니다.



크게 4가지의 기능을 제공합니다. 


| 주요 기능        | 설명                                                                     |
| ------------ | ---------------------------------------------------------------------- |
| **거실 모니터**   | 아침 브리핑, 월간 캘린더, 가족사진 슬라이드, 가족 한마디, 시사뉴스 화면을 규칙에 따라 순환 표시               |
| **카카오톡 챗봇**  | 단톡방과 1:1 채팅에서 `@코코`로 호출된 질문에 대답. 가족 일정 조회, 사진 업로드, 한마디 남기기 등 특수 기능도 수행 |
| **거실 음성 비서** | "코코야"라는 호출어를 인식. 이어지는 사용자의 질문에 대답. 필요하면 웹페이지나 글 카드를 화면에 표시하면서 설명       |
| **백오피스**     | `/admin/`에서 화면 순서, 모니터 켜고 끄는 시간, 목소리 크기, 서버 상태와 기록 손쉽게 관리              |


---

## 0. 동기

### 가족 각자의 일상을 공유하여 이야깃거리가 될 수 있도록.

저는 학기 중에는 기숙사에 살고, 또 겨울방학에는 미국으로 연수를 다녀올 예정입니다. 

**멀리 떨어져있고 바쁘다 보니 일상 공유도 어쩔 수 없이 뜸해지더라고요.** 



같이 집에 있는 **동생, 엄마, 아빠도 비슷합니다.** 

함께 모이는 시간은 주로 저녁식사 때인데, 대화보다는 각자 슥삭 밥만 먹고 사라집니다. 



> **각자 일상을 공유해주고, 이야깃거리를 던져주는 서비스가 있으면 좋겠다고 생각했습니다.**  

![거실 카운터 위의 코코 모니터](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/living-room.jpg)



각자 일정, 사진 등이 모니터를 통해 공유되도록 하여, 과거 추억에 대해 돌아보거나, 내가 몰랐던 가족의 일상을 알 수 있게 해주고 싶었습니다. 사진을 보면서 자연스럽게 그 주제로 얘기할 수 있도록 하고 싶었고요.



이 작은 동기 출발해서 가족들의 피드백을 들으면서 카톡 챗봇이나 음성 비서같은 기능을 넣다 보니 `Home Assistant`가 되었습니다.



---

## 1. 목적

> **우리 가족 4인 맞춤형  Home Assistant**


| 주요 기능    | 설명                                                                     |
| -------- | ---------------------------------------------------------------------- |
| 거실 모니터   | 아침 브리핑, 월간 캘린더, 가족사진 슬라이드, 가족 한마디, 시사뉴스 화면을 규칙에 따라 순환 표시               |
| 카카오톡 챗봇  | 단톡방과 1:1 채팅에서 `@코코`로 호출된 질문에 대답. 가족 일정 조회, 사진 업로드, 한마디 남기기 등 특수 기능도 수행 |
| 거실 음성 비서 | "코코야"라는 호출어를 인식. 이어지는 사용자의 질문에 대답. 필요하면 웹페이지나 글 카드를 화면에 표시하면서 설명       |
| 백오피스     | `/admin/`에서 화면 순서, 모니터 켜고 끄는 시간, 목소리 크기, 서버 상태와 기록 손쉽게 관리              |


![앵무새 코코](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/koko-parrot.png)

귀요미 마스코트 코코입니다.



---



## 2. 하드웨어

모니터 뒤에 라즈베리파이와 마이크 HAT, 카메라를 연결했습니다.


| 종류       | 모델                                                 |
| -------- | -------------------------------------------------- |
| 컴퓨터      | Raspberry Pi 5 Model B 16GB, Ubuntu                |
| 저장장치     | SanDisk Extreme microSDXC 128GB                    |
| 마이크와 스피커 | Seeed ReSpeaker 2-Mics Pi HAT v2.0, DFRobot 3W 스피커 |
| 카메라      | Raspberry Pi Camera Module 3 NoIR Wide             |
| 태블릿      | 샤오신패드 P11 Pro 2021, 카카오톡 중계용                       |
| 모니터      | 1920×1080 16:9                                     |


![모니터 뒤의 라즈베리파이 5](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/monitor-back.jpg)



&nbsp;

---



## 3. 구성

![코코 구성도](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/architecture.png)




| 부분           | 역할                          | 기술                                                                           |
| ------------ | --------------------------- | ---------------------------------------------------------------------------- |
| 거실 모니터 화면    | 키오스크 Chrome에 표시하는 웹페이지      | HTML, CSS, JS, 빌드 도구 없음                                                      |
| 코코 서버        | 외부 API 조회, 캐시, 화면과 챗봇 요청 처리 | Python 3 표준 라이브러리만 사용                                                        |
| 음성 대화        | 호출어 감지, 받아쓰기, 음성 합성         | livekit-wakeword, Silero VAD, SenseVoice, Edge TTS                           |
| Hermes Agent | 대화와 도구 호출                   | Nous Research Hermes Agent, 서버의 MCP 도구                                       |
| 태블릿          | 카카오톡 알림을 서버로 중계             | 메신저봇R, Tailscale                                                             |
| 외부 API       | 일정, 사진, 날씨, 지하철, 출근길, 뉴스    | Google Calendar, Google Drive, 기상청, 서울 열린데이터광장, 카카오모빌리티, SBS RSS, Google 알리미 |




---



## 4. 기능 상세 소개

### 4.1 거실 모니터

#### 4.1.1 브리핑 화면



- 날씨: `기상청 단기예보 API`(초단기실황, 초단기예보, 단기예보)로 하남시의 현재 날씨와 시간대별 예보를 표시
- 가족 일정: 공용 Google 계정의 `Google Calendar API`로 일정 정보를 로드하여 표시
- 지하철: `서울 열린데이터광장 지하철 시간표 API`로 5호선 하남시청역 방화 방면 다음 열차 2대를 표시. 
- 출근길: `카카오모빌리티 길찾기 API`로 아빠 회사까지 자차 소요 시간과 도착 예상 시각을 표시. 

![](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/image.png)



&nbsp;

#### 4.1.2 월간 캘린더 화면



- 공용 Google 계정의 가족 캘린더를 `Google Calendar API`로 5분마다 로드
- 우측 하단에 다가오는 기념일 표시. 
  - 30일 안으로 다가오거나 지난 지 7일이 안 된 기념일을 4개까지 표시
  - 기념일은 `챗봇`이나 `백오피스`에서 추가 가능. 
  - 음력 날짜도지원

![월간 캘린더 화면](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/screen-calendar.png)



#### 4.1.3 가족사진 슬라이드 화면

- `Google Drive API`로 가족별 하위 폴더(`엄마`, `아빠`, `다은`, `태현`, `가족전체`)의 사진을 받아 슬라이드 구성
- 촬영 날짜와 위치를 우측 하단에 표시. 
  - 위치는 좌표를 `카카오 로컬 API`로 지명으로 바꾸어 표시
- 사진 규격을 인식하고 자동 콜라주 진행
- 슬라이드 순서 로직
  - 찍은 날짜 순서대로 보여 준다. 
  - 다른 화면(브리핑 화면 등)에서 다시 사진 슬라이드 화면으로 전환될 때, 랜덤하게 이후 시점으로 건너 뛴다. 
  - 새 사진 묶음(Drive에 올린 지 3일 이내)과 이맘때 묶음(예전 해 오늘 날짜 앞뒤 3일에 찍은 사진)을 번갈아가며 보여준다. 
  - 횟수와 세부 설정은 백오피스에서 수정 가능

![](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/IMG_5576.jpeg)

![](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/IMG_5577.jpeg)



#### 4.1.4 가족 한마디 화면

- 챗봇 또는 백오피스에서 한마디 남기기 가능

![가족 한마디 화면](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/screen-notes.png)



#### 4.1.5 시사뉴스 페이지

- 좌측: `SBS 헤드라인 RSS`로 전국 주요 뉴스 3건
- 우측: `가족별로 등록한 Google 알리미 피드`로 관심사 뉴스 4건. 최신 발행 순으로, 구성원 색과 이름, 언론사를 함께 표시



![시사뉴스 화면](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/screen-news.png)

![](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/11.png)



### 4.2 카카오톡 챗봇

- 카카오 계정 발급을 위해 알뜰폰 계정을 개통함.
  - (가상 번호로 시도했으나 계속 정지를 먹어서.. 월 500원짜리 알뜰폰 요금제 사용)
- 공기계 태블릿에 `MessengerBot`을 설치하여 중계기로 사용
  - 카카오는 API나 이런걸 지원 안하기 때문에 훨씬 까다롭다. 특히 이미지나 메타데이터를 활용하는 기능 추가에 한계가 있다.
  - 그럼에도 가족들이 사용하는 것이 목표였기에, discord나 텔레그램을 사용할 수 없었다.



![단톡방에서 코코에게 추천을 묻는 대화](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/kakao-recommend.png)



### 4.3 거실 음성

- '코코야'라는 호출어를 인식하면, 음성 인식이 활성화된다. 
- "코코야"로 부르면 실시간으로 화면 하단에 인식한 말이 보여지게 된다.
- 자세한 로직은 이어지는 글에서 설명.



![음성으로 부탁하는 중](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/briefing-voice.jpg)

 



---



### 4.4 백오피스

올해 팀원들과 개발했던, `버디버드: 앵무새 말 가르치기 & 부재중 케어` 의 백오피스 디자인을 가져와서 사용했다.



비전공자인 가족들도 쉽게 제어가능하도록 만들었다. 

![백오피스 화면 전환 설정](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-rotation.png)



&nbsp;

![백오피스 가족 한마디 미리보기](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-notes-preview.png)



&nbsp;

![백오피스 가족 한마디 남기기](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-notes-post.png)



![백오피스 사진 슬라이드 설정](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-photos.png)



&nbsp;

![백오피스 기념일 관리](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-anniversary.png)



&nbsp;

![백오피스 상태 화면](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-status.png)



![백오피스 라즈베리 파이 상태](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-status-pi.png)



&nbsp;

![백오피스 기록 화면](https://daeunworld.xyz/CDN/Projects/2027-01-01-koko-home-assistant-overview/admin-logs.png)



&nbsp;

---



&nbsp;

&nbsp;