# 로드맵

| 단계 | 범위 |
| --- | --- |
| 0 | 공개 저장소, 문서·요구사항·추적성, 개발 환경과 CI, 이슈와 마일스톤 |
| 1 | 후보 소스·라이선스 검토, 우선 후보 PoC, 성능 실측, ADR 승인 요청 |
| 2 | 문서 모델, 쿼리 계약, 모듈 경계, 데이터 격리 및 저장 구조 |
| 3 | 인터랙티브 워크스페이스와 합성 예제 페이지 |
| 4 | 실제 적재, 집계, 필터, Marking, 피벗, 문서 저장과 Undo/Redo |
| 5 | 정확성, Playwright 필수 시나리오, 시각 회귀, 보안 및 성능 검증 |
| 6 | P1 고급 분석 및 P2 플랫폼 확장 |

상태와 증거는 [추적 매트릭스](../requirements/traceability.md)와 [검증 전략](../testing/strategy.md)에서 관리한다. 제품 엔진, 인증·격리, 분석 의미, 핵심 UX는 관련 ADR과 사용자 결정에 따라 진행한다.

## Phase 0 기록

공개 저장소와 `main`, 개발 기반, CI 및 요구사항 문서를 초기화했다. [이슈 #1](https://github.com/Juseong-cmd/web-analytics-studio/issues/1) · [초기 커밋](https://github.com/Juseong-cmd/web-analytics-studio/commit/16727bb) · [실행 증거](../testing/bootstrap-results.md)

## Phase 1 기록

15개 후보 코드 검토, 우선 후보 PoC 및 3개 데이터 규모에서 DuckDB와 HTTP 성능을 측정했다. Graphic Walker 실행은 라이선스 불확실성 때문에 보류했다. [이슈 #2](https://github.com/Juseong-cmd/web-analytics-studio/issues/2) · [후보 비교](../benchmarking/candidates.md) · [실측 결과](../benchmarking/results.md)

제품 인증·격리, 분석 엔진, 핵심 의미와 인터랙션은 승인 안건에 기록했다. [이슈 #3](https://github.com/Juseong-cmd/web-analytics-studio/issues/3) · [승인 안건](../adr/approval-phase-2.md)

`main`은 생성 시점에 보호 규칙이 비활성화되어 있었다. 초기 CI가 확인한 필수 검사 이름을 향후 규칙에 연결할 수 있다. [초기 CI](https://github.com/Juseong-cmd/web-analytics-studio/actions/runs/48480762260)

## Phase 2 진행 기록

외부 Impala 조회와 상위 연동 서비스의 OIDC 인증을 아키텍처에 반영했다. 등록 데이터셋 목록, 집계 API, 합성 데이터 탐색 화면, 조건부 결과 캐시와 계약 대역 검증을 추가했다. 후속 단계에서 PostgreSQL 문서 저장, 파일 업로드, Brush·원천 행 Marking 및 피벗을 구현했다. Impala 조회와 OIDC 로그인은 외부 시스템 연계로 제품 개발 범위를 종결했다. 실제 운영 연계 확인은 배포 범위다. [계약](../specifications/federated-query.md) · [테스트](../testing/query-foundation.md)

## 워크스페이스 후속 구현

Phase 2~5의 문서 영속화, 다중 페이지·시각화 편집, 버전형 파일 로딩, 집계·교차표·필터·원천 행 Marking 및 브라우저 검증을 확장했다. P1에서 계층 드릴다운·문서 변수·로컬 Join/Union·데이터 계보, P2에서 문서 버전 이력의 일부를 구현했다. [검증 결과](../testing/workspace-results.md) · [남은 단계](remaining-work.md)

## P0·P1 제품 배포 후보

파일 갱신과 자료 변환, 다중 레벨 계층, 관계 동작, 분포 선택, 리치 텍스트와 CSV를 포함한 배포 후보를 준비했다. 실제 상위 플랫폼과 외부 조회 연결은 배포 환경의 인계 범위다. [배포 명세](../specifications/p1-release.md) · [검증](../testing/p1-release-results.md) · [후속 범위](remaining-work.md)
