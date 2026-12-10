# 계산식·고급 시각화·공유 검증

2026-12-10에 macOS arm64에서 Python 3.12.16, DuckDB 1.4.5, PostgreSQL 17.12 및 Playwright Chromium을 사용했다. 모든 입력은 합성 데이터다.

| 검증 | 명령 및 결과 |
| --- | --- |
| Python, API 및 PostgreSQL 통합 | `WAS_TEST_POSTGRES_DSN`을 지정하고 `python -m pytest -q -c backend/pyproject.toml backend/tests benchmarks` 실행. 40개 통과 |
| 프런트엔드 타입과 빌드 | `npm --prefix frontend run build` 통과. 기존 차트 청크가 500 kB를 넘는 빌드 경고 |
| 요구사항 검증 | `python scripts/check_requirements.py` 실행. 179개 ID 추적 확인 |
| 의존성 검사 | `pip-audit -r backend/requirements-dev.txt -r backend/requirements-impala.txt`, `npm audit --audit-level=moderate` 모두 알려진 취약점 0건. 신규 의존성 없음 |
| 브라우저 E2E | `WAS_POSTGRES_DSN`을 지정하고 `npm --prefix frontend run test:e2e` 실행. 26개 통과 |

- [정답 데이터 자동 테스트](../../backend/tests/test_advanced_analysis.py)는 조건식, 타입 오류, 날짜·문자열 함수, 이동평균, 누락·중복, 계산 컬럼 기반 집계·Marking, 히스토그램과 박스플롯, 비교 지표 및 원천 행을 재집계한 피벗 총계를 비교한다.
- [공유 API 통합 테스트](../../backend/tests/test_workspace.py)는 메모리와 PostgreSQL에서 동일한 계약을 실행한다. 다른 발급자의 사용자 차단, 그룹·직접 권한, 잠긴 위젯의 메타데이터 제거, 편집 제한, 내보내기 권한, 권한 회수 후 캐시된 컨텍스트의 차단과 감사 행을 확인한다.
- [Playwright 시나리오](../../e2e/advanced.spec.ts)는 수식 오류와 저장·복원, 여섯 차트 렌더링과 결과값, 피벗 총계·조건부 서식, 공유 링크를 통한 열람과 회수를 확인한다. 초기 실행에서 차트 전환 시 직전 결과를 박스플롯에 전달하는 오류를 찾아 렌더러를 재설정하도록 수정했다. 이후 집계 선택자의 접근성 이름을 사용하는 테스트로 수정해 시나리오를 다시 검증했다.

[실제 Chromium 히트맵 화면](screenshots/advanced-heatmap.png) · [10만~1,000만 행 실측](../benchmarking/advanced-query-results.md)

운영 Impala 및 실제 위임 인증 허브에 연결하지 않은 상태에서 실행한 결과다. 운영 관리자 역할과 전역 감사 이벤트의 조회·보존은 별도 기능이다.
