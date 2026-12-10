# 운영 기능 검증

2026-12-10 macOS에서 Python 3.12, PostgreSQL 17.12, PostgreSQL 17.12 클라이언트, DuckDB 및 Chromium을 사용했다. 테스트 대상은 합성 데이터와 로컬 데이터베이스다. 백엔드 및 벤치마크 테스트 49개, Playwright 32개와 제품 빌드를 통과했다. 빌드에는 기존 차트 청크 크기 경고가 있다.

- 준비 상태의 정상, DB 실패, 없는 파일 볼륨, 저장 공간 부족을 확인했다. API 로그에 임의 URL 경로, 쿼리 문자열 및 예외 메시지가 포함되지 않는 것을 검사했다.
- 파일 갱신의 거절, 성공, 현재 분석 버전과 최신 성공의 구분, 소유자 격리 및 발행 후 마지막 기록 쓰기가 중단된 상황을 검사했다.
- 별도 로컬 PostgreSQL과 업로드 디렉터리에 실제로 백업했다. 새 PostgreSQL과 비어 있는 신규 파일 경로에 복구한 뒤 문서가 열리고 수치 집계가 8이며 갱신 이력이 보존되는 것을 확인했다. 기존 데이터베이스와 변조된 Parquet 백업을 거절했다.
- 브라우저에서 실패한 갱신 이력과 외부 호출로 발행된 최신 스냅샷을 확인한 뒤, 집계 구성을 유지하며 분석의 스냅샷을 바꿨다.

검증 명령은 저장소 루트에서 실행한다. 실제 백업 복구 테스트에서 임의 이름의 테스트 데이터베이스 생성·정리 권한과 PostgreSQL 클라이언트가 필요하다.

```sh
python -m pytest -q -c backend/pyproject.toml backend/tests benchmarks
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

백업 복구 테스트에는 `WAS_TEST_POSTGRES_DSN` 및 `WAS_TEST_BACKUP_BIN`을 지정한다. 후자는 `pg_dump`, `pg_restore`의 디렉터리다. 실제 운영 경보 수집, 백업 보관 매체 및 복구 시간 목표는 운영 환경 검증 범위다. [운영 절차](../roadmap/operations-runbook.md) · [PostgreSQL 복구 문서](https://www.postgresql.org/docs/current/app-pgrestore.html)

PostgreSQL CI 작업은 테스트 DB와 같은 고정 이미지로 PostgreSQL 백업 클라이언트를 실행한다. 실제 백업·복구 테스트가 임시 디렉터리의 합성 파일과 두 개의 테스트 데이터베이스를 검증한다. 운영 데이터베이스 및 보관소 연결은 배포 환경에서 검증한다. [CI 구성](../../.github/workflows/ci.yml)

문서 운영 검증은 서명된 그룹의 역할 분리, 다른 발급자 격리, 운영자 본문의 접근 거절, 이관 수신자의 데이터 권한, 리비전 경합, 회수의 멱등성과 감사 기록 실패에 따른 트랜잭션 롤백을 포함한다. [문서 운영 테스트](../../backend/tests/test_document_admin.py)
