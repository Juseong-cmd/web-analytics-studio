# Web Analytics Studio

Web Analytics Studio는 사용자가 데이터를 연결하고, 시각화를 편집하며, 필터와 행 선택으로 데이터를 탐색하는 확장형 웹 분석 플랫폼이다. 프로젝트는 Apache License 2.0을 적용한다.

현재 체크아웃은 문서, 독립 기술 PoC, 개발 환경 확인을 위한 상태 점검 API와 화면을 제공한다. 다중 사용자 분석 워크스페이스 구현은 [로드맵](docs/roadmap/progress.md)을 따른다.

## 로컬 실행

Python 3.12, Node.js 24 및 npm이 필요하다. 명령은 저장소 루트에서 실행한다.

```sh
python -m venv .venv
```

macOS/Linux에서 `source .venv/bin/activate`, Windows PowerShell에서 `.venv\Scripts\Activate.ps1`로 가상환경을 활성화한다.

```sh
python -m pip install -r backend/requirements-dev.txt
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
