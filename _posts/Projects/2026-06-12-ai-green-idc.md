---
layout: post
title: "[캡스톤디자인 1] AI Green IDC 데이터센터 냉각 최적화"
subheading: "LightGBM 부하 예측과 SAC 강화학습으로 PUE 오버헤드 7.8% 절감"
author: Daeun
categories: Projects
date: 2026-06-12 00:00:00 +0900
description: "서강대 캡스톤디자인 1에서 데이터센터 냉각 제어 시스템을 만든 기록입니다. 열역학 시뮬레이터를 직접 구현하고 LightGBM 부하 예측과 SAC 강화학습을 결합해 Rule-based 대비 PUE 오버헤드를 7.8% 줄였습니다."
banner:
image:
  path: "https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/dashboard-main.jpg"
  alt: "AI Green IDC 통합 관제 대시보드"
tags: 서강대 캡스톤디자인 2026년 데이터센터 냉각 PUE 강화학습 SAC LightGBM 시계열예측 열역학 Streamlit MSA
---
서강대 캡스톤디자인 1 과목에서 팀 짱돌로 4명의 팀원과 함께 '데이터센터 냉각 제어 시스템' 프로젝트를 진행했다.



열역학 시뮬레이터 환경에서 SAC 에이전트가 냉각 공급 온도를 정하고, LightGBM이 IT 부하와 냉각 수요를 예측한다.
나는 Forecast Service와 LightGBM 예측 모델을 맡았다.

## 요약

- **PUE: 1.1894 → 1.1747**
  - Rule-based 대비 PUE 오버헤드 7.8% 감소
  - 온도 위반율 0%
- **24시간 예측 MAPE**
  - IT 부하: 0.50%
  - 냉각 수요: 3.91%
- **KCC 2026 우수상 수상**

 

![AI Green IDC 통합 관제 대시보드](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/dashboard-main.jpg)

---

## 0. 용어


| 용어       | 뜻                                               |
| -------- | ----------------------------------------------- |
| PUE      | 데이터센터 전체 전력을 IT 장비 전력으로 나눈 값. 1.0에 가까울수록 효율이 높음 |
| PUE 오버헤드 | PUE − 1. 냉각처럼 IT 외 용도의 전력 비율                    |
| COP      | 칠러가 전력 1kW로 제거하는 열량                             |
| CRAH     | 서버실에 찬 공기를 공급하는 공조기                             |
| 습구온도     | 습도를 반영한 외기 온도. 냉각 모드 전환 기준                      |
| SAC      | Soft Actor-Critic. 연속 행동을 다루는 강화학습 알고리즘         |
| TD3, PPO | SAC와 비교한 강화학습 알고리즘                              |




## 1. 목표

목표는 Rule-based 제어보다 PUE가 낮은 냉각 제어 시스템이다.

![문제 정의](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-03-problem.jpg)

![프로젝트 목표](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-04-goal.jpg)

## 2. 시스템 구조

Dashboard, API Gateway, Forecast, Control, Simulation 서비스 5개가 REST API로 통신하도록 설계했다.

![시스템 아키텍처](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/architecture.png)

## 3. 데이터

공개 데이터 3개를 병합해 1년치 5분 단위 데이터 105,120행을 만들었다.

![데이터 파이프라인](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-10-data-pipeline.jpg)

## 4. 열역학 모델

냉각 부하, 칠러 COP, 팬 전력을 수식으로 직접 구현했다.
냉각 모드는 습구온도에 따라 Free Cooling, Hybrid, Chiller Only 중 하나로 전환한다.

![열역학 모델](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-11-thermo-model.jpg)

## 5. 부하 예측

SAC 에이전트가 냉각량을 미리 조절하려면 미래 IT 전력과 냉각 수요가 필요하다.
LightGBM으로 두 값을 예측했다.

![LightGBM 피처 설계](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-12-forecast-features.jpg)

분위수 5%, 50%, 95%를 각각 학습해 90% 예측 구간을 계산했다.
상한값은 부하 급증에 대비한 냉각 여유분의 기준으로 사용한다.

![LightGBM Quantile 모델](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-13-forecast-quantile.jpg)

5분 뒤인 t+1 한 시점만 예측하고, 예측값을 입력에 다시 추가해 168시간까지 반복한다.

![재귀 다단계 예측 구조](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/recursive-forecast.png)

![대시보드 예측 화면](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/dashboard-forecast.jpg)

## 6. SAC 제어

에이전트의 행동은 CRAH 공급 온도 1개이고 범위는 18~25°C다.
관측값은 시간, 외기, CPU 사용률, 존 온도, 습구온도 등 9개다.

![SAC 알고리즘과 학습 설계](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-14-sac-design.jpg)

![관측값과 행동](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-15-sac-observation.jpg)

보상은 온도 위반이 있으면 위반만, 없으면 PUE만 반영한다.

![보상 함수 설계](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-16-reward.jpg)

Safe Cap: 존 온도가 26.5°C를 넘으면 SAC 에이전트의 판단과 관계없이 공급 온도를 18°C로 고정한다.

![Safe Cap](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-22-safe-cap.jpg)

## 7. 결과

SAC, TD3, PPO 중 SAC의 PUE가 가장 낮았다.
랜덤 시드 4개의 PUE 표준편차는 0.0014다.

![RL 제어 정책 비교](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-17-policy-compare.jpg)

![목표 대비 달성](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-18-result-summary.jpg)

![결론과 기대 효과](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/slide-25-conclusion.jpg)

## 8. 대시보드

Streamlit 대시보드에서 위기 시나리오를 재생하며 SAC와 Rule-based를 비교할 수 있다.

![AI Green IDC 시연 영상](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/demo-thumbnail.jpg)

![RL vs Rule-based 화면](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/dashboard-rl-vs-rule.jpg)

![3D 데이터센터 뷰](https://daeunworld.xyz/CDN/Projects/2026-06-12-ai-green-idc/dashboard-3d.jpg)

## 9. KCC 2026 논문 발표

이 프로젝트를 논문으로 정리해 KCC 2026에서 발표했고, 학부생 논문경진대회 우수상을 받았다.

- [KCC 2026 우수상 후기]({% post_url Projects/2026-06-26-kcc2026-presentation %})
- [GitHub: KKapStone/Green-IDC-Optimizer](https://github.com/KKapStone/Green-IDC-Optimizer)