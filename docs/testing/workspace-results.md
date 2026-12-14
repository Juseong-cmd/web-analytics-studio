# 워크스페이스 검증 결과

macOS arm64, Python 3.12, Node.js 24, Chromium, PostgreSQL 17.12의 임시 DB와 DuckDB 1.4.5에서 검증했다. 공개 테스트 입력은 합성 데이터다.

| 검증 | 범위 |
| --- | --- |
| pytest 29개 통과 | PostgreSQL 동시 갱신·버전 이력·권한, 범위와 Row ID, 임파라 계약 대역, CSV·TSV·Parquet, 소유 파일 변환과 합성 집계 |
| Playwright 23개 통과 | 초기 접속과 합성 데이터, 업로드, 차트 생성·축·집계·색상·필터, 클릭·Brush·다중 Marking·제한 및 해제, 교차표, 배치·크기·페이지, 저장·복원, Undo/Redo, 잘못된 입력, 사용자 격리 및 버전 이력 |
| 시각 회귀 | macOS Chromium의 고정 viewport에서 일반 막대 차트 기준 이미지 비교. Ubuntu 및 Windows는 기능 테스트를 실행 |
| 감사 | Python 잠금과 npm 감사에서 알려진 취약점 보고 0건. 운영 허브와 실제 Impala 실행은 배포 설정이 필요한 검증 항목 |

[실행한 4페이지 예제의 Overview 화면](workspace-example.png) · [브라우저 테스트](../../e2e/workspace.spec.ts) · [DB·API 테스트](../../backend/tests/test_workspace.py)

## 성능 재측정

10만, 100만, 1,000만 합성 행을 다시 측정했다. 동일 연결의 1,000만 행 DuckDB 그룹 집계는 p95 17.69 ms, 로컬 HTTP 그룹 집계는 p95 25.81 ms, 로컬 HTTP 피벗은 p95 122.86 ms였다. 엔진 쿼리는 7회, HTTP 쿼리는 10회이며 이전과 동일한 고정 쿼리를 실행했다. 이 값은 운영 Impala 연결·원격 스캔·동시 사용자 수치를 포함하지 않는다.

[엔진 재측정 원시 결과](../benchmarking/workspace-duckdb-results.jsonl) · [HTTP 재측정 원시 결과](../benchmarking/workspace-http-results.jsonl)

첫 3개 OS CI에서는 화면 높이에 따른 드래그 대상 위치 때문에 재배치 검사가 실패했다. 드래그 데이터에 시각화 ID를 명시하고, 두 카드의 렌더링이 끝난 뒤 드롭 위치를 지정했다. 수정 후 로컬에서는 드래그 시나리오 3회 반복과 전체 브라우저 테스트 23개가 통과했다.

## 화면 배치와 인터랙션

2026-12-14 macOS Chromium에서 전체 Playwright 33개와 프론트엔드 빌드가 통과했다. 네 예제 페이지의 실제 결과와 캔버스 아래 탭 배치, 공유 인라인 패널, 삭제 모달의 초기 포커스·Esc 취소·삭제 확인·Undo 복원을 검증했다. [최신 합성 예제 화면](workspace-example.png) · [UI·UX 명세](../ux/workspace.md)

1920×1080 검증을 추가한 뒤 전체 Playwright 34개와 프론트엔드 빌드가 통과했다. 합성 예제에서 워크스페이스 폭은 1,100px에서 1,888px로, 중앙 그리드 폭은 619px에서 1,407px로 넓어졌다. 본문을 스크롤하는 동안 탭이 뷰포트에 남고 탭을 전환하면 새 페이지의 첫 시각화로 돌아오는 것을 검증했다.

의미 토큰, 버튼 위계, 차트 팔레트와 데스크톱 툴바 밀도를 조정했다. 1920×1080 합성 Overview에서 캔버스 시작점은 화면 상단 467px에서 349px로 이동했다. macOS Chromium의 막대 차트 기준 이미지를 의도한 색·폭 변경에 맞춰 갱신한 뒤 전체 Playwright 34개와 프론트엔드 빌드가 통과했다.
