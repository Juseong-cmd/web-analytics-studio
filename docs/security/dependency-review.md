# 초기 보안 및 라이선스 검토

2026-12-10에 `pip-audit`로 백엔드 개발 잠금과 Python PoC 의존성을, `npm audit --audit-level=moderate`로 앱과 브라우저 PoC 잠금을 검사했다. 네 검사에서 알려진 취약점 보고는 0건이었다.

- 제품 소스는 Apache-2.0으로 초기화했으며 GitHub의 라이선스 감지를 확인했다.
- React, FastAPI, Pydantic은 MIT이고 Uvicorn, Starlette는 BSD-3-Clause다. DuckDB(MIT), Perspective(Apache-2.0), ECharts(Apache-2.0), Mosaic(BSD-3-Clause 고지 포함)는 PoC에서 검토했다.
- npm 잠금의 하위 의존성에 Apache-2.0, BSD-3-Clause, ISC, MIT, MPL-2.0이 있고 PoC에는 0BSD도 있다. `lightningcss`는 MPL-2.0 개발 도구이며, PoC의 `json-bignum`은 npm 잠금에 SPDX 필드가 비어 있어 패키지의 MIT LICENSE를 직접 확인했다. `Mosaic → DuckDB-Wasm → Arrow → json-bignum`은 PoC 의존성이다.
- 배포할 번들과 네이티브 바이너리의 라이선스 고지는 실제 배포 단위에서 확인한다. ECharts NOTICE 및 하위 ZRender 고지, Mosaic 배포물의 저작권 고지를 확인 목록에 둔다.
- Graphic Walker 저장소의 Apache LICENSE와 별도 브랜딩 문서, AG Grid Community 및 Enterprise의 다른 라이선스, Metabase의 AGPL과 상용 영역을 각각 확인했다. 관련 소스와 원문 링크는 [후보 코드 검토](../benchmarking/candidates.md)에 있다.
- 현재 API는 로컬 개발용 고정 상태 응답만 제공한다. 합성 입력만 다루는 PoC 고정 쿼리는 제품 API에서 제공하지 않는다. 인증, 인가, 업로드 및 데이터 격리 검토는 [위협 모델](threat-model.md)과 ADR-0013의 수용 기준에 따라 후속 진행한다.

조회 기반에서는 ECharts 6.1.0을 런타임에 채택했다. 웹 빌드는 React·Scheduler, ECharts 및 하위 ZRender·tslib의 설치 패키지에서 라이선스·NOTICE 파일을 수집해 `dist/third-party-notices.txt`에 포함한다. Impyla 0.24.0(Apache-2.0)은 선택 설치이며 PyJWT의 서명 검증 의존성과 함께 감사했다.

문서 저장에는 Psycopg 3.3.10 및 배포 옵션 `psycopg-binary`를 잠금 설치한다. 두 패키지의 배포 메타데이터는 LGPL-3.0-only다. 애플리케이션은 배포 패키지를 별도 의존성으로 사용하며, 완성 서버 이미지 배포 시 이 런타임의 고지를 함께 확인한다. 업로드 및 문서의 소유권, 동시 쓰기 조건, 크기·포맷 검증 회귀를 추가했다.

구조화 요청의 JSON 본문은 파싱 전에 최대 2 MiB로 제한한다. 바이너리 업로드는 별도의 20 MiB 스트림 상한을 사용한다. 길이 정보가 없는 요청에도 상한을 적용하는지 회귀 테스트한다.
