# P0·P1 배포 후보 검증

2026-12-10에 macOS, Python 3.12, DuckDB 1.4.5와 PostgreSQL 17.12에서 합성 데이터로 검증했다.

| 검사 | 결과 |
| --- | --- |
| `WAS_TEST_POSTGRES_DSN` 사용 pytest와 PoC | 45개 통과 |
| Playwright와 PostgreSQL | 31개 통과. 리치 텍스트와 CSV, 관계 기반 선택, 파일 갱신, 히스토그램 구간, 다단계 계층·서식의 5개 시나리오 추가 |
| TypeScript·Vite 빌드 | 통과. 기존 기본 차트 청크의 500 kB 경고가 남아 있다. |
| 운영 진입점 스모크 | 빌드 서빙, API 401, 합성 서명 토큰, 업로드 후 집계와 문서 리비전 읽기 통과 |
| 요구사항 일관성 | 179개 ID 검사 통과 |

합성 스모크는 실제 외부 시스템 대신 테스트 서명과 로컬 런타임을 사용했다. 선행 워크스페이스와 고급 분석 결과, 운영 연결 책임은 관련 문서에 남긴다. [배포 절차](../roadmap/deploy-p1.md) · [고급 분석 성능 실측](../benchmarking/advanced-query-results.md)
