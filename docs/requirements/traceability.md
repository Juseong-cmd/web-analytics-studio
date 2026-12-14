# 요구사항 추적 매트릭스

Approved는 마스터 명세의 요구사항 확정을 뜻한다. Proposed는 범위나 의미가 아직 결정되지 않은 신규 항목에 쓴다. In Progress, Implemented, Verified, Blocked, Deferred는 구현 및 검증 진행에 맞춰 변경하며 Verified에는 실행한 테스트 증거가 필요하다. `—`는 아직 연결할 구현 또는 테스트 증거가 없음을 뜻한다.

| ID | 상태 | 명세 | 관련 ADR 번호 | 구현 | 테스트 증거 |
| --- | --- | --- | --- | --- | --- | --- |
| REQ-DATA-001 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-002 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-003 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-004 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-005 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-006 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-007 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-008 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-009 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-010 | Verified | [명세](../specifications/p1-release.md) | 0009 | [구현](../../backend/app/uploads.py) | [검증](../testing/p1-release-results.md) |
| REQ-DATA-011 | Verified | [명세](../specifications/analysis.md) | 0009 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DATA-012 | Implemented | [명세](../specifications/federated-query.md) | 0004 / 0009 | [Impala Adapter](../../backend/app/query/engines.py) | [검증](../testing/query-foundation.md) |
| REQ-WORK-001 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-002 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-003 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-004 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-005 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-006 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-007 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-008 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-009 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-010 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-011 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-012 | Implemented | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-WORK-013 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-001 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-002 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-003 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-004 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-005 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-006 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-007 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-VIS-008 | Verified | [명세](../ux/workspace.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-001 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-002 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-003 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-004 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-005 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-006 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-007 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-008 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-009 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-010 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-011 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-012 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-013 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-014 | Implemented | [명세](../specifications/p1-release.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [검증](../testing/p1-release-results.md) |
| REQ-PROP-015 | Implemented | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PROP-016 | Verified | [명세](../ux/workspace.md) | 0005 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-001 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-002 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-003 | Implemented | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-004 | Implemented | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-005 | Implemented | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-006 | Implemented | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-007 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-008 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-009 | Implemented | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-FILTER-010 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-001 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-002 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-003 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-004 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-005 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-006 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-007 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-008 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-009 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-010 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-011 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-012 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-MARK-013 | Verified | [명세](../specifications/analysis.md) | 0007 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-001 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-002 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-003 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-004 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-005 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-006 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-007 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-DOC-008 | Verified | [명세](../specifications/analysis.md) | 0006 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-SEC-001 | In Progress | [명세](../security/threat-model.md) | 0012 / 0013 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-SEC-002 | Verified | [명세](../security/threat-model.md) | 0012 / 0013 | [구현](../../backend/app/document_routes.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-SEC-003 | In Progress | [명세](../security/threat-model.md) | 0012 / 0013 | [인가 경계](../../backend/app/main.py) | [조회 기반 검증](../testing/query-foundation.md) |
| REQ-SEC-004 | Verified | [명세](../security/threat-model.md) | 0012 / 0013 | [구현](../../backend/app/document_routes.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-SEC-005 | Verified | [명세](../security/threat-model.md) | 0012 / 0013 | [구현](../../backend/app/document_routes.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-SEC-006 | Verified | [명세](../specifications/p1-release.md) | 0008 / 0012 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/p1-release-results.md) |
| REQ-SEC-007 | In Progress | [명세](../security/threat-model.md) | 0012 / 0013 | [쿼리 계획](../../backend/app/query/planner.py) | [조회 기반 검증](../testing/query-foundation.md) |
| REQ-SEC-008 | Implemented | [명세](../security/threat-model.md) | 0012 / 0013 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-SEC-009 | Approved | [명세](../security/threat-model.md) | 0012 / 0013 | — | — |
| REQ-SEC-010 | Implemented | [명세](../specifications/p1-release.md) | 0004 / 0012 | [구현](../../backend/app/query/engines.py) | [검증](../testing/p1-release-results.md) |
| REQ-SEC-011 | Implemented | [명세](../specifications/data-functions.md) | 0017 | [구현](../../backend/app/function_registry.py) | [검증](../../backend/tests/test_data_functions.py) |
| REQ-SEC-012 | Implemented | [명세](../specifications/federated-query.md) | 0013 | [자격 증명 검증기](../../backend/app/identity.py) | [검증](../testing/query-foundation.md) |
| REQ-UX-001 | In Progress | [명세](../ux/workspace.md) | 0015 / [0018 제안](../adr/0018.md) | [툴바 구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [배치 검증](../testing/workspace-results.md#화면-배치와-인터랙션) |
| REQ-UX-002 | Implemented | [명세](../ux/workspace.md) | 0015 | [레이아웃 구현](../../frontend/src/analysis/AnalysisEditor.tsx) | [배치 검증](../testing/workspace-results.md#화면-배치와-인터랙션) |
| REQ-UX-003 | Approved | [명세](../ux/workspace.md) | 0015 | — | — |
| REQ-UX-004 | Approved | [명세](../ux/workspace.md) | 0015 | — | — |
| REQ-UX-005 | Approved | [명세](../ux/workspace.md) | 0015 | — | — |
| REQ-UX-006 | Approved | [명세](../ux/workspace.md) | 0015 | — | — |
| REQ-UX-007 | Approved | [명세](../ux/workspace.md) | 0015 | — | — |
| REQ-UX-008 | Approved | [명세](../ux/workspace.md) | 0015 | — | — |
| REQ-UX-009 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../examples/documents/energy-workspace.json) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-UX-010 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../examples/documents/energy-workspace.json) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-UX-011 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../examples/documents/energy-workspace.json) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-UX-012 | Verified | [명세](../ux/workspace.md) | 0015 | [구현](../../examples/documents/energy-workspace.json) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-UX-013 | In Progress | [명세](../ux/workspace.md) | 0015 | [구현](../../e2e/workspace.spec.ts) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ARCH-001 | Verified | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | [React](../../frontend/src/main.tsx), [FastAPI](../../backend/app/main.py) | [개발 기반 검증](../testing/bootstrap-results.md) |
| REQ-ARCH-002 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-ARCH-003 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-ARCH-004 | In Progress | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | [렌더러](../../frontend/src/analysis/BarChart.tsx), [엔진](../../backend/app/query/engines.py) | [조회 기반 검증](../testing/query-foundation.md) |
| REQ-ARCH-005 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-ARCH-006 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-ARCH-007 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-ARCH-008 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-ARCH-009 | Approved | [명세](../architecture/system.md) | 0001–0005 / 0009 / 0010 | — | — |
| REQ-PERF-001 | Verified | [명세](../benchmarking/plan.md) | 0004 / 0011 | [DuckDB PoC](../../benchmarks/duckdb_poc.py) | [실측](../benchmarking/results.md) |
| REQ-PERF-002 | Verified | [명세](../benchmarking/plan.md) | 0004 / 0011 | [DuckDB PoC](../../benchmarks/duckdb_poc.py) | [실측](../benchmarking/results.md) |
| REQ-PERF-003 | Verified | [명세](../benchmarking/plan.md) | 0004 / 0011 | [HTTP PoC](../../benchmarks/duckdb_http_poc.py), [브라우저 PoC](../../benchmarks/browser/echarts.spec.mjs) | [실측](../benchmarking/results.md) |
| REQ-PERF-004 | In Progress | [명세](../benchmarking/plan.md) | 0004 / 0011 | [HTTP 부하 PoC](../../benchmarks/duckdb_http_poc.py) | [동시 요청 및 연결 재사용](../benchmarking/results.md) |
| REQ-PERF-005 | Verified | [명세](../benchmarking/plan.md) | 0004 / 0011 | [측정 코드](../../benchmarks/duckdb_poc.py) | [실측](../benchmarking/results.md) |
| REQ-PERF-006 | In Progress | [명세](../benchmarking/plan.md) | 0004 / 0011 | [캐시와 제한](../../backend/app/query/service.py) | [조회 기반 검증](../testing/query-foundation.md) |
| REQ-PERF-007 | In Progress | [명세](../specifications/federated-query.md) | 0004 / 0009 | [쿼리 캐시](../../backend/app/query/service.py) | [검증](../testing/query-foundation.md) |
| REQ-QA-001 | In Progress | [명세](../testing/strategy.md) | 0011 | [계약 테스트](../../backend/tests/test_health.py) | [개발 기반 검증](../testing/bootstrap-results.md) |
| REQ-QA-002 | Approved | [명세](../testing/strategy.md) | 0011 | — | — |
| REQ-QA-003 | Verified | [명세](../testing/strategy.md) | 0011 | [브라우저 검증](../../e2e/workspace.spec.ts) | [23개 통과](../testing/workspace-results.md) |
| REQ-QA-004 | In Progress | [명세](../testing/strategy.md) | 0011 | [Golden PoC](../../benchmarks/test_duckdb_poc.py) | [정확성 결과](../benchmarking/results.md) |
| REQ-QA-005 | In Progress | [명세](../testing/strategy.md) | 0011 | [구현](../../backend/tests/test_workspace.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-QA-006 | In Progress | [명세](../testing/strategy.md) | 0011 | [구현](../../e2e/visual.spec.ts) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-QA-007 | Verified | [명세](../testing/strategy.md) | 0011 | [CI](../../.github/workflows/ci.yml) | [3개 OS 초기 CI](../testing/bootstrap-results.md) |
| REQ-OPS-001 | Verified | [명세](../roadmap/progress.md) | 0011 / 0012 | [LICENSE](../../LICENSE) | [공개 저장소 및 라이선스 감지](https://github.com/Juseong-cmd/web-analytics-studio/blob/main/LICENSE) |
| REQ-OPS-002 | In Progress | [명세](../specifications/operations-readiness.md) | 0011 / 0012 | [구현](../../scripts/operations_backup.py) | [검증](../testing/operations-results.md) |
| REQ-OPS-003 | In Progress | [명세](../roadmap/progress.md) | 0011 / 0012 | [마일스톤](https://github.com/Juseong-cmd/web-analytics-studio/milestones) | — |
| REQ-OPS-004 | In Progress | [명세](../roadmap/progress.md) | 0011 / 0012 | [기여 안내](../../CONTRIBUTING.md) | — |
| REQ-OPS-005 | Verified | [명세](../roadmap/progress.md) | 0011 / 0012 | [npm lock](../../frontend/package-lock.json), [Python lock](../../backend/requirements.txt) | [개발 기반 검증](../testing/bootstrap-results.md) |
| REQ-OPS-006 | In Progress | [명세](../roadmap/progress.md) | 0011 / 0012 | [ADR](../adr/README.md), [추적 검사](../../scripts/check_requirements.py) | [개발 기반 검증](../testing/bootstrap-results.md) |
| REQ-OPS-007 | Implemented | [명세](../roadmap/progress.md) | 0011 / 0012 | [후보 검토](../benchmarking/candidates.md) | [PoC 실측](../benchmarking/results.md) |
| REQ-ADV-001 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-002 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-003 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../frontend/src/analysis/ExpressionEditor.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-004 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../frontend/src/analysis/ExpressionEditor.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-005 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-006 | Implemented | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-007 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-008 | Verified | [명세](../specifications/p1-release.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/p1-release-results.md) |
| REQ-ADV-009 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0008 | [구현](../../backend/app/query/expressions.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-010 | Verified | [명세](../specifications/p1-release.md) | 0008 / 0015 | [구현](../../frontend/src/analysis/QueryProperties.tsx) | [검증](../testing/p1-release-results.md) |
| REQ-ADV-011 | Verified | [명세](../roadmap/progress.md) | 0008 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ADV-012 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/AdvancedChart.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-013 | Verified | [명세](../roadmap/progress.md) | 0008 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ADV-014 | Verified | [명세](../roadmap/progress.md) | 0008 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ADV-015 | Verified | [명세](../specifications/p1-release.md) | 0006 / 0015 | [구현](../../frontend/src/analysis/TextWidgets.tsx) | [검증](../testing/p1-release-results.md) |
| REQ-ADV-016 | Verified | [명세](../roadmap/progress.md) | 0008 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ADV-017 | Verified | [명세](../specifications/p1-release.md) | 0007 / 0013 | [구현](../../backend/app/document_routes.py) | [검증](../testing/p1-release-results.md) |
| REQ-ADV-018 | Verified | [명세](../roadmap/progress.md) | 0008 | [구현](../../backend/app/uploads.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ADV-019 | Verified | [명세](../specifications/p1-release.md) | 0009 | [구현](../../backend/app/uploads.py) | [검증](../testing/p1-release-results.md) |
| REQ-ADV-020 | Implemented | [명세](../roadmap/progress.md) | 0008 | [구현](../../frontend/src/analysis/DataCanvas.tsx) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-ADV-021 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/AdvancedChart.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-022 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/AdvancedChart.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-023 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/AdvancedChart.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-024 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/AdvancedChart.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-025 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0005 / 0014 | [구현](../../frontend/src/analysis/AdvancedChart.tsx) | [검증](../testing/advanced-analysis-results.md) |
| REQ-ADV-026 | Verified | [명세](../specifications/p1-release.md) | 0005 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [검증](../testing/p1-release-results.md) |
| REQ-ADV-027 | Verified | [명세](../specifications/p1-release.md) | 0005 / 0013 | [구현](../../frontend/src/analysis/VisualizationPanel.tsx) | [검증](../testing/p1-release-results.md) |
| REQ-PLAT-001 | Implemented | [명세](../specifications/data-functions.md) | 0017 | [구현](../../backend/app/function_registry.py) | [검증](../../backend/tests/test_data_functions.py) |
| REQ-PLAT-002 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-003 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-004 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-005 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-006 | Implemented | [명세](../specifications/operations-readiness.md) | 0001 / 0013 | [구현](../../backend/app/refresh.py) | [검증](../testing/operations-results.md) |
| REQ-PLAT-007 | Verified | [명세](../roadmap/progress.md) | 0001 / 0013 | [구현](../../backend/app/documents.py) | [워크스페이스 검증](../testing/workspace-results.md) |
| REQ-PLAT-008 | Verified | [명세](../specifications/advanced-analysis-collaboration.md) | 0013 | [구현](../../backend/app/documents.py) | [검증](../testing/advanced-analysis-results.md) |
| REQ-PLAT-009 | Deferred | [외부 인증 범위](../roadmap/remaining-work.md) | 0001 / 0013 | — | — |
| REQ-PLAT-010 | Implemented | [문서 운영 명세](../specifications/document-operations.md) | 0013 / 0016 | [관리 API](../../backend/app/document_admin.py) | [검증](../testing/operations-results.md) |
| REQ-PLAT-011 | Implemented | [문서 운영 명세](../specifications/document-operations.md) | 0013 / 0016 | [관리 API](../../backend/app/document_admin.py) | [검증](../testing/operations-results.md) |
| REQ-PLAT-012 | Implemented | [명세](../specifications/operations-readiness.md) | 0001 / 0013 | [구현](../../backend/app/operations.py) | [검증](../testing/operations-results.md) |
| REQ-PLAT-013 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-014 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-015 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-016 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |
| REQ-PLAT-017 | Approved | [명세](../roadmap/progress.md) | 0001 / 0013 | — | — |

REQ-DATA-012와 REQ-SEC-012의 Implemented는 읽기 전용 어댑터와 위임 자격 증명 검증 구현을 뜻한다. 실제 운영 연계 확인은 배포 범위다. REQ-PLAT-009의 자체 인증·SSO 확장은 상위 플랫폼 연계 결정에 따라 현재 제품 범위에서 보류한다. [연계 범위](../roadmap/remaining-work.md)
