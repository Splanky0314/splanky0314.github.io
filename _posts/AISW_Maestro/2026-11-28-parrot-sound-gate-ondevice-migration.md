---
layout: post
title: "앵무새 소리 판정 모델(parrot-sound-gate) 온디바이스로 이관"
subheading: "백엔드 서버 유지비 절감을 위해 parrot-sound-gate를 온디바이스 단으로 내리는 방안에 대한 기록"
author: Daeun
categories: AISW_Maestro
date: 2026-11-28 00:00:00 +0900
description: "앵무새 소리 판정이 진행되는 위치를 기존 서버 Lambda에서 온디바이스 앱으로 변경해 백엔드 역할과 비용을 줄이는 방안입니다. 기존 서버에서 사용하던 Perch 2.0 판정 모델의 임베딩 부분(45MB)만 앱에 포함해 판정 결과를 그대로 유지했고, 태블릿에서 10초 클립 385ms와 30분 연속 실행 시 발열 변화 없음을 확인했습니다."
banner: "https://cdn.jsdelivr.net/gh/splanky0314/CDN/AISW_Maestro/AISW_Maestro_background.png"
image:
  path: "https://cdn.jsdelivr.net/gh/splanky0314/CDN/AISW_Maestro/2026-11-28-parrot-sound-gate-ondevice-migration/ondevice-flow-current.png"
  alt: "현재 판정 흐름. 빨간 점선은 이 방안으로 없어지는 구성 요소"
tags: AISW마에스트로 17기 2026년 서울센터 버디버드 다희혁 앵무새 parrot_sound_gate Perch 온디바이스 ONNX 백엔드 비용
---

## 0. 용어 정리

- parrot-sound-gate: 앵무새 소리 판정 모델을 의미한다.



## 1. parrot-sound-gate 온디바이스 이관 시, 판정 파이프라인의 변화

아래는 기존 판정 파이프라인에 대한 설명이다. 

- 앱이 온디바이스에서 캡쳐된 모든 VAD 클립을 업로드
- 서버에서 parrot-sound-gate로 앵무새 소리인지 판정하고 결과를 저장
- 아래 이미지에서 빨간 점선은 이 방안을 채택하면 없어지게 되는 단계임.

![현재 판정 흐름. 빨간 점선은 이 방안으로 없어지는 구성 요소](https://cdn.jsdelivr.net/gh/splanky0314/CDN/AISW_Maestro/2026-11-28-parrot-sound-gate-ondevice-migration/ondevice-flow-current.png)



온디바이스 이관 방안을 채택하면 아래와 같은 파이프라인이 된다.

- 온디바이스에서 parrot-sound-gate로 앵무새 소리 여부를 판정
- 앵무새 소리로 판정된 클립과 결과만 서버로 전송

![온디바이스 판정 흐름](https://cdn.jsdelivr.net/gh/splanky0314/CDN/AISW_Maestro/2026-11-28-parrot-sound-gate-ondevice-migration/ondevice-flow-proposed.png)



---



## 2. 방안 상세 설명

> 서버가 사용하는 판정 모델을 그대로 앱에 포함시킨다.

- 판정 모델: Perch 2.0 임베딩, parrot-sound-gate-2.0.0
- Perch 모델 크기: 409MB → 45MB
  - perch 2.0에서 사용하지 않는 species classification head를 제외하고 임베딩 추출 부분만 사용
    - → 용량 대폭 절감됨

- 실행 환경: ONNX Runtime, 기기 CPU
- 배포 위치: Hugging Face `buddybird-ai/parrot-sound-gate-mobile`, 태그 `v2.1.0` 

서버와 같은 모델이기 때문에 기존 probe와 임계값을 그대로 사용한다.



---



## 3. 실제 기기 테스트 결과


| 측정        | 항목      | 결과                                  |
| --------- | ------- | ----------------------------------- |
| 단발 측정     | 출력 일치   | 태블릿 출력과 서버 기준값의 코사인 유사도 1.000000    |
| 단발 측정     | 처리 시간   | 10초 클립 385ms                        |
| 단발 측정     | 메모리     | 실행 중 최대 약 280MB 추가                  |
| 30분 연속 측정 | 처리 시간   | 중앙값 377ms, 30분 동안 일정                |
| 30분 연속 측정 | CPU 사용량 | 코어 1개의 7%                           |
| 30분 연속 측정 | CPU 온도  | 5분 구간별 중앙값 35.2\~40.7℃, 대기 상태 35.6℃ |


- 측정 기기: Lenovo Tab P11 Pro Gen2(Snapdragon 870), 2스레드
- 30분 연속 측정 조건: 10초마다 10초 클립 1개 판정
  - VAD 구간이 최대 10초라서 실제 사용에서 부하가 가장 큰 조건
  - CPU 온도는 첫 5분이 가장 높았고 이후 대기 상태 수준 유지
- 측정 범위: 모델 단독 실행



&nbsp;

## 4. 백엔드 역할 변경사항


| 구분         | 항목                                                      |
| ---------- | ------------------------------------------------------- |
| 필요 없어지는 기능 | - 판별 Lambda 실행<br>- 판별 큐와 결과 큐 메시지<br>- 비앵무새 클립 업로드와 저장 |
| 그대로 필요한 기능 | - 판정 결과 수신과 저장<br>- 앵무새 클립 업로드와 저장<br>- 모사 판정 Lambda    |


- 판정 결과를 보내지 않는 구버전 앱이 남아 있는 동안 판별 Lambda를 유지해야 한다. 

- 또는 업데이트를 강제해야 한다. 



---



## 5. Trade Off 장단점

- 앱 용량: 약 80MB 증가
  - 모델 45MB와 ONNX Runtime 라이브러리 35MB, 압축 전 기준
- 기기 부하: 보급형 Android에서 처리 시간 증가 예상
  - 보급형 Android와 iPhone에서의 동작 추가 검증 필요. 
  - 카메라와 WebRTC를 함께 실행하는 상태의 발열도 추가 테스트 필요.
- 로직 이중화: 구버전 앱용 판별 Lambda가 남아 있는 동안

- 비앵무새 데이터 수집 중단: 비앵무새 클립이 서버에 오지 않아 라벨링, 하드네거티브 수집, 오판 확인이 불가능



---



## 6. 검토했던 후보 대안


| 후보                  | 크기      | 판단                                              |
| ------------------- | ------- | ----------------------------------------------- |
| Perch 임베딩 FP32 ONNX | 45MB    | 채택. 서버와 출력이 같음                                  |
| Perch 전체 ONNX       | 409MB   | 용량 기준 초과로 제외                                    |
| Perch TFLite FP16   | 205MB   | 종 분류 헤드를 포함해 크기 기준 초과로 제외                       |
| Perch TFLite int8   | 105MB   | probe 재학습 필요, recall 1.2%p 감소                   |
| Perch 임베딩 FP16 ONNX | 23MB    | FP32의 385ms보다 느린 513ms, 출력 불일치(코사인 유사도 0.945)   |
| YAMNet              | 약 4MB   | recall 0.62로 정확도 부족                             |
| BirdNET             | 해당 없음   | 비상업 라이선스                                        |
| CED, EfficientAT    | 측정하지 않음 | 파라미터 1M\~5.5M의 일반 소리 모델이라 probe 재학습 필요, 평가하지 않음 |


