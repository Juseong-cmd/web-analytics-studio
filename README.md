# Web Analytics Studio

Web Analytics Studio는 사용자가 데이터를 연결하고, 시각화를 편집하며, 필터와 행 선택으로 데이터를 탐색하는 확장형 웹 분석 플랫폼이다. 프로젝트는 Apache License 2.0을 적용한다.

파일 데이터와 합성 데이터로 여러 페이지의 분석 문서를 구성할 수 있다. 수식, 고급 시각화, 피벗 총계, 사용자·그룹별 문서 공유를 제공한다. 외부 조회와 위임 인증의 운영 연결 및 나머지 분석 기능은 [로드맵](docs/roadmap/progress.md)을 따른다.

## 로컬 실행

Python 3.12, Node.js 24 및 npm이 필요하다. 명령은 저장소 루트에서 실행한다.

```sh
python -m venv .venv
```

macOS/Linux에서 `source .venv/bin/activate`, Windows PowerShell에서 `.venv\Scripts\Activate.ps1`로 가상환경을 활성화한다.

```sh
python -m pip install -r backend/requirements-dev.txt -r backend/requirements-impala.txt
npm --prefix frontend ci
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

별도 터미널에서 `npm --prefix frontend run dev`를 실행한 뒤 http://127.0.0.1:5173 을 연다. API 계약은 http://127.0.0.1:8000/openapi.json 에서 확인할 수 있다.

```sh
python scripts/check_requirements.py
python -m pytest -c backend/pyproject.toml backend/tests
npm --prefix frontend run build
cd frontend
npx playwright install chromium
npm run test:e2e
```

- [요구사항](docs/requirements/baseline.md) 및 [추적 매트릭스](docs/requirements/traceability.md)
- [아키텍처](docs/architecture/system.md) 및 [ADR](docs/adr/README.md)
- [벤치마킹](docs/benchmarking/plan.md) 및 [테스트 전략](docs/testing/strategy.md)
- [기여 안내](CONTRIBUTING.md), [보안 정책](SECURITY.md), [변경 이력](CHANGELOG.md)
- [실측 벤치마킹](docs/benchmarking/results.md), [보안·라이선스 검토](docs/security/dependency-review.md), [Phase 2 승인 안건](docs/adr/approval-phase-2.md)

## 합성 데이터로 분석 화면 실행

기본 서버의 분석 API는 검증 가능한 자격 증명이 들어오기 전까지 접근을 거부한다. 합성 데이터를 사용하려면 로컬 전용 데모 진입점을 실행한다.

```sh
WAS_DEMO_TOKEN=local-demo python -m uvicorn backend.app.demo:create_demo_from_env --factory --host 127.0.0.1 --port 8000
```

별도 터미널에서 `VITE_ENABLE_SYNTHETIC_DEMO=1 npm --prefix frontend run dev`를 실행한다. Windows PowerShell에서는 해당 터미널에 `$env:WAS_DEMO_TOKEN = "local-demo"`, `$env:VITE_ENABLE_SYNTHETIC_DEMO = "1"`을 각각 설정하고 환경 변수 접두어 없이 각 실행 명령을 사용한다. http://127.0.0.1:5173/demo 에서 토큰을 입력하고 그룹, 측정값, 집계 또는 필터를 변경한다.

- [Impala 및 위임 인증 연동](docs/specifications/federated-query.md)
- [집계 API 검증과 캐시 실측](docs/testing/query-foundation.md)

## 파일 데이터와 문서 저장

합성 데모에서 **Load example workspace**를 선택하면 Overview, Trend Analysis, Detail Analysis, Data Exploration을 실제 API 데이터로 열 수 있다. 업로드와 불변 Parquet 변환을 사용하려면 FastAPI 프로세스에 쓰기 가능한 `WAS_UPLOAD_ROOT`를 설정한다. 합성 데모는 설정이 없으면 메모리 문서 저장소를 사용하며 서버 재시작 시 문서가 사라진다.

운영과 영속 저장 검증에서는 사전에 준비한 PostgreSQL 데이터베이스의 연결 URI를 `WAS_POSTGRES_DSN`으로 제공한다. 최초 실행은 해당 스키마에 문서, 리비전, 공유 및 공유 변경 감사 테이블을 만들 권한을 사용한다. 연결 설정과 데이터 경로는 배포별로 주입한다.

macOS/Linux의 로컬 예시는 다음과 같다.

```sh
WAS_UPLOAD_ROOT=runtime-data/uploads WAS_DEMO_TOKEN=local-demo python -m uvicorn backend.app.demo:create_demo_from_env --factory --host 127.0.0.1 --port 8000
```

Windows PowerShell에서는 `$env:WAS_UPLOAD_ROOT = "runtime-data/uploads"`와 `$env:WAS_DEMO_TOKEN = "local-demo"`를 먼저 설정한다. PostgreSQL 테스트는 별도의 테스트 데이터베이스 연결을 `WAS_TEST_POSTGRES_DSN`으로 설정한 뒤 `python -m pytest -c backend/pyproject.toml backend/tests benchmarks -q`로 실행한다.

[화면 배치와 인터랙션 명세](docs/ux/workspace.md) · [워크스페이스·문서 명세](docs/specifications/workspace-persistence.md) · [검증 결과](docs/testing/workspace-results.md) · [남은 단계와 승인 항목](docs/roadmap/remaining-work.md)

[계산식·고급 차트·문서 공유 명세](docs/specifications/advanced-analysis-collaboration.md) · [고급 분석 검증](docs/testing/advanced-analysis-results.md)

## 제품 배포

[빌드·설정·실행과 배포 점검](docs/roadmap/deploy-p1.md) · [P0·P1 분석 기능 계약](docs/specifications/p1-release.md)
