# 오픈소스 후보 코드 검토

2026-12-10에 GitHub 기본 브랜치의 소스, 라이선스, 패키지 선언과 테스트·CI 경로를 확인했다. 아래 링크는 검토한 커밋에 고정했다. 마지막 push는 저장소 메타데이터이며 릴리스 지원 정책과는 별도로 평가한다. 통합 비용은 비교용 정성 평가다. Adapt 후보는 ADR 승인 전 상태다.

## graphic-walker

- 분류 Reference · 통합 비용 중간~높음 · 라이선스 Apache-2.0 · 확인 시점 마지막 push 2026-12-02.
- 시각화 편집기의 store, 브라우저 computation과 Renderer 경계를 확인했다. getComputation과 React 컴포넌트를 노출한다. 내부 문서나 상태를 직접 채택하면 분석 의미와 교체 비용이 커진다. [소스 1](https://github.com/Kanaries/graphic-walker/blob/d1b03860e863681c22b7f65dab887d7b8393ac4a/packages/graphic-walker/src/index.tsx) [소스 2](https://github.com/Kanaries/graphic-walker/blob/d1b03860e863681c22b7f65dab887d7b8393ac4a/packages/graphic-walker/src/computation/index.ts)
- React에 포함할 수 있고 FastAPI 연동은 별도 계산 계약이 필요하다. 별도 브랜딩 문서의 적용 범위를 확인하기 전 설치·재배포를 보류한다. [라이선스 또는 고지](https://github.com/Kanaries/graphic-walker/blob/d1b03860e863681c22b7f65dab887d7b8393ac4a/LICENSE2) [CI 파일](https://github.com/Kanaries/graphic-walker/blob/d1b03860e863681c22b7f65dab887d7b8393ac4a/.github/workflows/auto-build.yml)

## pygwalker

- 분류 Reference · 통합 비용 중간 · 라이선스 Apache-2.0 · 확인 시점 마지막 push 2026-12-08.
- Python 데이터 파서와 Streamlit 앱 진입점이 데이터 프레임을 브라우저 분석 UI로 연결한다. 입력 파싱과 사용자 워크스페이스의 소유권을 분리하는 패턴을 참고한다. [소스 1](https://github.com/Kanaries/pygwalker/blob/6afdc4557135649825c25e79443e1113c68aca02/pygwalker/data_parsers/base.py) [소스 2](https://github.com/Kanaries/pygwalker/blob/6afdc4557135649825c25e79443e1113c68aca02/pygwalker/api/streamlit.py)
- FastAPI 독립 API에는 새로운 어댑터가 필요하다. Python과 웹 런타임 의존성이 함께 증가한다. [라이선스 또는 고지](https://github.com/Kanaries/pygwalker/blob/6afdc4557135649825c25e79443e1113c68aca02/LICENSE) [CI 파일](https://github.com/Kanaries/pygwalker/blob/6afdc4557135649825c25e79443e1113c68aca02/.github/workflows/auto-ci.yml)

## perspective

- 분류 Evaluate · 통합 비용 중간 · 라이선스 Apache-2.0 · 확인 시점 마지막 push 2026-12-07.
- Rust 로컬 세션에 요청 처리·종료 경계가 있고 Datagrid 및 View 설정은 group_by/split_by, filters, aggregates를 제공한다. Python PoC에서 행·열 피벗과 Null을 검증했다. [소스 1](https://github.com/perspective-dev/perspective/blob/d6fd124e595d655344a57f3667a31a17908ec636/rust/perspective-server/src/local_session.rs) [소스 2](https://github.com/perspective-dev/perspective/blob/d6fd124e595d655344a57f3667a31a17908ec636/rust/perspective-js/test/js/view_config.spec.js)
- React 웹 컴포넌트 또는 Python 서버 연동이 가능하다. WASM·worker/세션 관리 및 브라우저 데이터 범위가 운영 비용을 결정한다. [라이선스 또는 고지](https://github.com/perspective-dev/perspective/blob/d6fd124e595d655344a57f3667a31a17908ec636/LICENSE.md) [View 테스트](https://github.com/perspective-dev/perspective/blob/d6fd124e595d655344a57f3667a31a17908ec636/rust/perspective-js/test/js/view_config.spec.js)

## mosaic

- 분류 Reference · 통합 비용 중간 · 라이선스 BSD-3-Clause 및 파일 내 고지 · 확인 시점 마지막 push 2026-12-10.
- Selection의 결합 및 대상 클라이언트 제외와 Coordinator의 쿼리 조정 책임을 확인했다. REST Connector가 데이터베이스 연결 경계를 형성한다. [소스 1](https://github.com/uwdata/mosaic/blob/e5ad6047ca452af5b5215545d4731455e5a33d8a/packages/mosaic/core/src/Selection.ts) [소스 2](https://github.com/uwdata/mosaic/blob/e5ad6047ca452af5b5215545d4731455e5a33d8a/packages/mosaic/core/src/Coordinator.ts)
- React의 상태와 FastAPI에 연결하려면 직렬화와 인가 경계가 필요하다. 선택의 서버 소유 방식과 원천 Row ID는 자체 계약을 유지한다. [라이선스 또는 고지](https://github.com/uwdata/mosaic/blob/e5ad6047ca452af5b5215545d4731455e5a33d8a/LICENSE) [CI 파일](https://github.com/uwdata/mosaic/blob/e5ad6047ca452af5b5215545d4731455e5a33d8a/.github/workflows/deploy.yml)

## superset

- 분류 Reference · 통합 비용 높음 · 라이선스 Apache-2.0 · 확인 시점 마지막 push 2026-12-10.
- QueryContext가 QueryObject 및 캐시·취소 문맥을 처리한다. SecurityManager는 권한의 중앙 경계로 검토했다. [소스 1](https://github.com/apache/superset/blob/cc5d2ef2cb43d35f5ef35d5f815445b9fa0cf191/superset/common/query_context.py) [소스 2](https://github.com/apache/superset/blob/cc5d2ef2cb43d35f5ef35d5f815445b9fa0cf191/superset/security/manager.py)
- 전체 스택 도입은 운영 구조 변경을 요구한다. 쿼리 취소와 캐시 키 설계만 참고한다. [라이선스 또는 고지](https://github.com/apache/superset/blob/cc5d2ef2cb43d35f5ef35d5f815445b9fa0cf191/LICENSE.txt) [CI 파일](https://github.com/apache/superset/blob/cc5d2ef2cb43d35f5ef35d5f815445b9fa0cf191/.github/workflows/asf-allowlist-check.yml)

## metabase

- 분류 Reference · 통합 비용 높음 · 라이선스 AGPL 및 상용 영역 · 확인 시점 마지막 push 2026-12-10.
- Query Processor 파이프라인과 React Query Builder, 권한 DB 계층을 검토했다. 작성 스펙, 쿼리 실행, 권한의 분리를 참고한다. [소스 1](https://github.com/metabase/metabase/blob/6e51bb09bef8268e18a9a14c72cae9f35d07a1d8/src/metabase/query_processor.clj) [소스 2](https://github.com/metabase/metabase/blob/6e51bb09bef8268e18a9a14c72cae9f35d07a1d8/frontend/src/metabase/query_builder/containers/QueryBuilder.tsx)
- 전체 런타임 연결은 Clojure 서비스와 별도 인증 경계를 요구한다. AGPL 및 상용 영역이 공존하며 코드 재사용은 평가 범위 밖이다. [라이선스 또는 고지](https://github.com/metabase/metabase/blob/6e51bb09bef8268e18a9a14c72cae9f35d07a1d8/LICENSE.txt) [CI 파일](https://github.com/metabase/metabase/blob/6e51bb09bef8268e18a9a14c72cae9f35d07a1d8/.github/workflows/ai-benchmark.yml)

## echarts

- 분류 Adapt 후보 · 통합 비용 중간 · 라이선스 Apache-2.0 · 확인 시점 마지막 push 2026-12-09.
- Global Model과 SeriesData에 옵션과 시리즈 상태가 있다. BrushView 및 visualEncoding과 실제 클릭·Brush 이벤트를 확인했다. [소스 1](https://github.com/apache/echarts/blob/148c42448612ed24bb2b03d467ec8653df2a1011/src/component/brush/BrushView.ts) [소스 2](https://github.com/apache/echarts/blob/148c42448612ed24bb2b03d467ec8653df2a1011/src/component/brush/visualEncoding.ts)
- 렌더와 이벤트를 프런트엔드 Adapter에 배치한다. ZRender·하위 고지 검토, 자체 그룹 키 매핑과 키보드 보완이 필요하다. [라이선스 또는 고지](https://github.com/apache/echarts/blob/148c42448612ed24bb2b03d467ec8653df2a1011/NOTICE) [CI 파일](https://github.com/apache/echarts/blob/148c42448612ed24bb2b03d467ec8653df2a1011/.github/workflows/ci.yml)

## vega-lite

- 분류 Evaluate · 통합 비용 중간 · 라이선스 BSD-3-Clause · 확인 시점 마지막 push 2026-12-08.
- Unit 컴파일이 인코딩·데이터·선택을 Vega 명세로 변환한다. 선택 및 데이터 조립 모듈을 검토했다. [소스 1](https://github.com/vega/vega-lite/blob/3b5f5d4c3f084420d8abbbfc7a8dd5bdbf7b1adc/src/compile/unit.ts) [소스 2](https://github.com/vega/vega-lite/blob/3b5f5d4c3f084420d8abbbfc7a8dd5bdbf7b1adc/src/compile/selection/assemble.ts)
- 브라우저 Adapter로 적용 가능하다. 컴파일·런타임과 제품 스펙의 매핑, 데이터 로더 경계를 검증해야 한다. [라이선스 또는 고지](https://github.com/vega/vega-lite/blob/3b5f5d4c3f084420d8abbbfc7a8dd5bdbf7b1adc/LICENSE) [CI 파일](https://github.com/vega/vega-lite/blob/3b5f5d4c3f084420d8abbbfc7a8dd5bdbf7b1adc/.github/workflows/approve-dependabot.yml)

## duckdb

- 분류 Adapt 후보 · 통합 비용 중간 · 라이선스 MIT · 확인 시점 마지막 push 2026-12-09.
- Planner가 논리 계획을 구성하고 물리 hash aggregate와 PivotRef가 분석 경로를 제공한다. Python 휠로 실측과 Golden 검증을 했다. [소스 1](https://github.com/duckdb/duckdb/blob/b9101fd1e4708907fb1d26cdc6c8602cb6101947/src/planner/planner.cpp) [소스 2](https://github.com/duckdb/duckdb/blob/b9101fd1e4708907fb1d26cdc6c8602cb6101947/src/execution/operator/aggregate/physical_hash_aggregate.cpp)
- FastAPI 뒤에 서버 Adapter를 두는 후보. 임베디드 실행의 리소스 경쟁, 파일 범위와 확장 자동 설치 경계를 검증해야 한다. [라이선스 또는 고지](https://github.com/duckdb/duckdb/blob/b9101fd1e4708907fb1d26cdc6c8602cb6101947/LICENSE) [CI 파일](https://github.com/duckdb/duckdb/blob/b9101fd1e4708907fb1d26cdc6c8602cb6101947/.github/workflows/Android.yml)

## duckdb-wasm

- 분류 Evaluate · 통합 비용 높음 · 라이선스 MIT · 확인 시점 마지막 push 2026-12-08.
- 플랫폼별 WASM 선택, 비동기 바인딩과 Worker 실행 위치를 확인했다. 브라우저에 분석 데이터를 제공할 때 프런트에서 계산할 수 있다. [소스 1](https://github.com/duckdb/duckdb-wasm/blob/fcfa769524c0afcd45fa126cae637b6d1a81e548/packages/duckdb-wasm/src/parallel/async_bindings.ts) [소스 2](https://github.com/duckdb/duckdb-wasm/blob/fcfa769524c0afcd45fa126cae637b6d1a81e548/packages/duckdb-wasm/src/platform.ts)
- 네트워크 요청, 바이너리 자체 호스팅, 브라우저 메모리와 데이터 반출 정책이 제약이다. [라이선스 또는 고지](https://github.com/duckdb/duckdb-wasm/blob/fcfa769524c0afcd45fa126cae637b6d1a81e548/LICENSE) [CI 파일](https://github.com/duckdb/duckdb-wasm/blob/fcfa769524c0afcd45fa126cae637b6d1a81e548/.github/workflows/InternalIssuesCreateMirror.yml)

## polars

- 분류 Evaluate · 통합 비용 중간 · 라이선스 MIT · 확인 시점 마지막 push 2026-12-10.
- LazyFrame과 계획 IR을 토대로 스캔·변환을 지연 실행하는 구조를 검토했다. P1 데이터 변환 후보로 남긴다. [소스 1](https://github.com/pola-rs/polars/blob/1fe9e053c8196e74550c0e9205d0db0d75109916/crates/polars-lazy/src/frame/mod.rs) [소스 2](https://github.com/pola-rs/polars/blob/1fe9e053c8196e74550c0e9205d0db0d75109916/crates/polars-plan/src/plans/ir/dot.rs)
- FastAPI Python 환경과 통합 가능하다. Arrow 변환, 표현식 호환과 DuckDB로의 전달 비용을 비교해야 한다. [라이선스 또는 고지](https://github.com/pola-rs/polars/blob/1fe9e053c8196e74550c0e9205d0db0d75109916/LICENSE) [CI 파일](https://github.com/pola-rs/polars/blob/1fe9e053c8196e74550c0e9205d0db0d75109916/.github/workflows/benchmark-remote.yml)

## sqlglot

- 분류 Evaluate · 통합 비용 중간 · 라이선스 MIT · 확인 시점 마지막 push 2026-12-10.
- Python parser의 표현식 AST와 optimizer/qualify의 컬럼 정규화를 검토했다. SQL 구조를 다루는 파서 후보이다. [소스 1](https://github.com/tobymao/sqlglot/blob/31d74693135bee05f66b94f8b3dbaad265bffc19/sqlglot/parser.py) [소스 2](https://github.com/tobymao/sqlglot/blob/31d74693135bee05f66b94f8b3dbaad265bffc19/sqlglot/optimizer/qualify.py)
- 서버에 적용하기 쉬우며 별도의 AST 허용 목록과 자원 제한이 필요하다. 엔진 방언과 업그레이드가 교체 비용이다. [라이선스 또는 고지](https://github.com/tobymao/sqlglot/blob/31d74693135bee05f66b94f8b3dbaad265bffc19/LICENSE) [CI 파일](https://github.com/tobymao/sqlglot/blob/31d74693135bee05f66b94f8b3dbaad265bffc19/.github/workflows/benchmark-sqlglot.yml)

## ag-grid

- 분류 Evaluate · 통합 비용 중간 · 라이선스 MIT Community 및 Commercial Enterprise · 확인 시점 마지막 push 2026-12-10.
- React 래퍼와 ClientSideRowModel, 상용 PivotStage를 비교했다. Community 그리드에 서버에서 계산한 피벗 결과를 표시하는 방식이 후보이다. [소스 1](https://github.com/ag-grid/ag-grid/blob/76d2dae3533e71871b5254e46b41d92e6437ec3f/packages/ag-grid-community/src/clientSideRowModel/clientSideRowModel.ts) [소스 2](https://github.com/ag-grid/ag-grid/blob/76d2dae3533e71871b5254e46b41d92e6437ec3f/packages/ag-grid-enterprise/src/pivot/pivotStage.ts)
- Community MIT, Enterprise Commercial을 별도로 관리한다. 상용 피벗에 의존하면 제품 범위에 라이선스 검토가 필요하다. [라이선스 또는 고지](https://github.com/ag-grid/ag-grid/blob/76d2dae3533e71871b5254e46b41d92e6437ec3f/LICENSE.txt) [CI 파일](https://github.com/ag-grid/ag-grid/blob/76d2dae3533e71871b5254e46b41d92e6437ec3f/.github/workflows/accessibility.yml)

## react-grid-layout

- 분류 Evaluate · 통합 비용 낮음~중간 · 라이선스 MIT · 확인 시점 마지막 push 2026-12-07.
- 레이아웃 충돌 검출 및 컨테이너 폭 훅이 React 화면 배치에 직접 대응한다. 좌표와 이벤트를 별도 LayoutSpec에 기록할 수 있다. [소스 1](https://github.com/react-grid-layout/react-grid-layout/blob/0952c56b4f2ece0fb788caccbf2db281d541664f/src/core/collision.ts) [소스 2](https://github.com/react-grid-layout/react-grid-layout/blob/0952c56b4f2ece0fb788caccbf2db281d541664f/src/react/hooks/useContainerWidth.ts)
- 서버는 좌표만 저장한다. 키보드 이동·크기 변경과 Undo 단위를 검증한다. [라이선스 또는 고지](https://github.com/react-grid-layout/react-grid-layout/blob/0952c56b4f2ece0fb788caccbf2db281d541664f/LICENSE) [CI 파일](https://github.com/react-grid-layout/react-grid-layout/blob/0952c56b4f2ece0fb788caccbf2db281d541664f/.github/workflows/audit.yml)

## monaco-editor

- 분류 Evaluate · 통합 비용 중간 · 라이선스 MIT · 확인 시점 마지막 push 2026-12-10.
- JSON 모드와 언어 Worker 경계를 확인했다. Expression 진단·완성 제안은 별도 언어 서비스가 필요하다. [소스 1](https://github.com/microsoft/monaco-editor/blob/e9e9150579fa9c3681559eb8370e8df10d9f01b3/src/languages/features/json/jsonMode.ts) [소스 2](https://github.com/microsoft/monaco-editor/blob/e9e9150579fa9c3681559eb8370e8df10d9f01b3/src/languages/features/css/workerManager.ts)
- React/Vite에서 Worker 자산을 자체 호스팅할 수 있다. 초기 로드와 다중 Worker, 서버 검증 규칙과의 정합성 비용이 있다. [라이선스 또는 고지](https://github.com/microsoft/monaco-editor/blob/e9e9150579fa9c3681559eb8370e8df10d9f01b3/LICENSE.txt) [CI 파일](https://github.com/microsoft/monaco-editor/blob/e9e9150579fa9c3681559eb8370e8df10d9f01b3/.github/workflows/ci.yml)

## 의존성과 네트워크

서버 DuckDB PoC는 알려진 확장의 자동 설치 및 자동 로딩을 끈 로컬 파일 구성이다. ECharts PoC는 Vite 로컬 서버에서 패키지를 제공한다. Mosaic PoC는 SQL Predicate 구성만 실행하며 원격 Connector는 사용하지 않는다. Perspective PoC는 로컬 Python Table과 View로 실행했다. 그 밖의 후보는 소스 수준 검토이며 외부 요청 정책, 하위 의존성 전체 감사, 브라우저 및 서버 지원 범위는 후보 채택 전 별도로 확인한다.

## 대표 테스트와 패키지 경계

아래 테스트는 소스 수준에서 확인했다. 이 저장소에서 실행한 테스트 증거는 [PoC 결과](results.md)에 기록했다.

| 후보 | 대표 테스트 | 패키지 경계 |
| --- | --- | --- |
| graphic-walker | [workflow.conformance.test.ts](https://github.com/Kanaries/graphic-walker/blob/d1b03860e863681c22b7f65dab887d7b8393ac4a/packages/computation-conformance/src/workflow.conformance.test.ts) | React peer, MobX 및 차트 의존성 [패키지 선언](https://github.com/Kanaries/graphic-walker/blob/d1b03860e863681c22b7f65dab887d7b8393ac4a/packages/graphic-walker/package.json) |
| pygwalker | [test_data_parsers.py](https://github.com/Kanaries/pygwalker/blob/6afdc4557135649825c25e79443e1113c68aca02/tests/test_data_parsers.py) | Python 런타임·데이터 프레임 통합과 웹 UI 연동 [패키지 선언](https://github.com/Kanaries/pygwalker/blob/6afdc4557135649825c25e79443e1113c68aca02/pyproject.toml) |
| perspective | [view_config.spec.js](https://github.com/perspective-dev/perspective/blob/d6fd124e595d655344a57f3667a31a17908ec636/rust/perspective-js/test/js/view_config.spec.js) | Rust workspace와 JS 패키지 [패키지 선언](https://github.com/perspective-dev/perspective/blob/d6fd124e595d655344a57f3667a31a17908ec636/Cargo.toml) |
| mosaic | [selection.test.ts](https://github.com/uwdata/mosaic/blob/e5ad6047ca452af5b5215545d4731455e5a33d8a/packages/mosaic/core/test/selection.test.ts) | DuckDB-Wasm, Mosaic SQL 계층 [패키지 선언](https://github.com/uwdata/mosaic/blob/e5ad6047ca452af5b5215545d4731455e5a33d8a/packages/mosaic/core/package.json) |
| superset | [test_query_context_factory.py](https://github.com/apache/superset/blob/cc5d2ef2cb43d35f5ef35d5f815445b9fa0cf191/tests/unit_tests/common/test_query_context_factory.py) | Python 데이터베이스 드라이버와 서버 런타임 [패키지 선언](https://github.com/apache/superset/blob/cc5d2ef2cb43d35f5ef35d5f815445b9fa0cf191/pyproject.toml) |
| metabase | [api_test.clj](https://github.com/metabase/metabase/blob/6e51bb09bef8268e18a9a14c72cae9f35d07a1d8/test/metabase/query_processor/api_test.clj) | Clojure 서버 및 React 프런트엔드 [패키지 선언](https://github.com/metabase/metabase/blob/6e51bb09bef8268e18a9a14c72cae9f35d07a1d8/deps.edn) |
| echarts | [BrushController.test.ts](https://github.com/apache/echarts/blob/148c42448612ed24bb2b03d467ec8653df2a1011/test/ut/spec/component/helper/BrushController.test.ts) | ZRender 렌더링 계층 [패키지 선언](https://github.com/apache/echarts/blob/148c42448612ed24bb2b03d467ec8653df2a1011/package.json) |
| vega-lite | [selectioncompat.test.ts](https://github.com/vega/vega-lite/blob/3b5f5d4c3f084420d8abbbfc7a8dd5bdbf7b1adc/test/normalize/selectioncompat.test.ts) | Vega 컴파일·렌더링 의존성 [패키지 선언](https://github.com/vega/vega-lite/blob/3b5f5d4c3f084420d8abbbfc7a8dd5bdbf7b1adc/package.json) |
| duckdb | [test_pivot.test](https://github.com/duckdb/duckdb/blob/b9101fd1e4708907fb1d26cdc6c8602cb6101947/test/sql/pivot/test_pivot.test) | C++ 빌드 및 엔진 확장 경계 |
| duckdb-wasm | [batch_stream_async.test.ts](https://github.com/duckdb/duckdb-wasm/blob/fcfa769524c0afcd45fa126cae637b6d1a81e548/packages/duckdb-wasm/test/batch_stream_async.test.ts) | Rust 및 웹 모듈의 WASM 패키지 계층 [패키지 선언](https://github.com/duckdb/duckdb-wasm/blob/fcfa769524c0afcd45fa126cae637b6d1a81e548/packages/duckdb-wasm/package.json) |
| polars | [test_group_by.py](https://github.com/pola-rs/polars/blob/1fe9e053c8196e74550c0e9205d0db0d75109916/py-polars/tests/benchmark/test_group_by.py) | Rust workspace와 선택적 언어 바인딩 [패키지 선언](https://github.com/pola-rs/polars/blob/1fe9e053c8196e74550c0e9205d0db0d75109916/Cargo.toml) |
| sqlglot | [test_parser.py](https://github.com/tobymao/sqlglot/blob/31d74693135bee05f66b94f8b3dbaad265bffc19/tests/test_parser.py) | Python 패키지와 선택적 실행·파서 의존성 [패키지 선언](https://github.com/tobymao/sqlglot/blob/31d74693135bee05f66b94f8b3dbaad265bffc19/pyproject.toml) |
| ag-grid | [pivot-column-sort.test.ts](https://github.com/ag-grid/ag-grid/blob/76d2dae3533e71871b5254e46b41d92e6437ec3f/testing/behavioural/src/sorting/pivot-column-sort.test.ts) | Community 그리드 패키지 및 독립 Enterprise 패키지 [패키지 선언](https://github.com/ag-grid/ag-grid/blob/76d2dae3533e71871b5254e46b41d92e6437ec3f/packages/ag-grid-community/package.json) |
| react-grid-layout | [collision.golden-test.ts](https://github.com/react-grid-layout/react-grid-layout/blob/0952c56b4f2ece0fb788caccbf2db281d541664f/test/golden/cases/collision.golden-test.ts) | React peer 및 Drag/Resize 관련 의존성 [패키지 선언](https://github.com/react-grid-layout/react-grid-layout/blob/0952c56b4f2ece0fb788caccbf2db281d541664f/package.json) |
| monaco-editor | [custom-worker.js](https://github.com/microsoft/monaco-editor/blob/e9e9150579fa9c3681559eb8370e8df10d9f01b3/test/manual/typescript/custom-worker.js) | 언어 서비스 Worker 및 에디터 배포 구성 [패키지 선언](https://github.com/microsoft/monaco-editor/blob/e9e9150579fa9c3681559eb8370e8df10d9f01b3/package.json) |
