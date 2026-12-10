# 요구사항 기준선

2026-12-10 마스터 명세의 기능 및 비기능 요구사항이다. P0, P1, P2는 구현 순서를 뜻한다. 세부 수용 기준은 연결된 명세와 검증 목록에서 관리한다.

| ID | 우선순위 | 요구사항 |
| --- | --- | --- |
| REQ-DATA-001 | P0 | CSV 로딩 |
| REQ-DATA-002 | P0 | TSV 로딩 |
| REQ-DATA-003 | P0 | Parquet 로딩 |
| REQ-DATA-004 | P0 | 데이터 타입 자동 추론 |
| REQ-DATA-005 | P0 | 컬럼 타입 수정 |
| REQ-DATA-006 | P0 | 테이블 목록 및 컬럼 메타데이터 |
| REQ-DATA-007 | P0 | 데이터 미리보기 |
| REQ-DATA-008 | P0 | Null 및 Missing Value 처리 |
| REQ-DATA-009 | P0 | 데이터 소스 교체 |
| REQ-DATA-010 | P0 | 데이터 소스 갱신 |
| REQ-DATA-011 | P0 | 안정적인 Row Identity |
| REQ-DATA-012 | P0 | 등록 데이터셋을 Impala에서 읽기 전용으로 조회 |
| REQ-WORK-001 | P0 | 다중 Analysis Document |
| REQ-WORK-002 | P0 | 다중 Page 및 Page Tab |
| REQ-WORK-003 | P0 | Visualization 추가 |
| REQ-WORK-004 | P0 | Visualization 복제 |
| REQ-WORK-005 | P0 | Visualization 삭제 |
| REQ-WORK-006 | P0 | 시각화 Drag & Drop |
| REQ-WORK-007 | P0 | 시각화 Resize |
| REQ-WORK-008 | P0 | Visualization Title 수정 |
| REQ-WORK-009 | P0 | Context Menu |
| REQ-WORK-010 | P0 | Properties Panel |
| REQ-WORK-011 | P0 | 전체 화면 |
| REQ-WORK-012 | P0 | 패널 접기·펼치기 및 크기 조절 |
| REQ-WORK-013 | P0 | Undo / Redo |
| REQ-VIS-001 | P0 | Bar Chart |
| REQ-VIS-002 | P0 | Stacked Bar Chart |
| REQ-VIS-003 | P0 | Line Chart |
| REQ-VIS-004 | P0 | Scatter Plot |
| REQ-VIS-005 | P0 | Pie / Donut Chart |
| REQ-VIS-006 | P0 | KPI / Indicator |
| REQ-VIS-007 | P0 | Data Table |
| REQ-VIS-008 | P0 | Cross Table / Pivot Table |
| REQ-PROP-001 | P0 | X/Y Axis Selector |
| REQ-PROP-002 | P0 | Category/Value Axis Selector |
| REQ-PROP-003 | P0 | Aggregation Selector |
| REQ-PROP-004 | P0 | Color By |
| REQ-PROP-005 | P0 | Size By |
| REQ-PROP-006 | P0 | Shape By |
| REQ-PROP-007 | P0 | Stack / Group By |
| REQ-PROP-008 | P0 | Sorting |
| REQ-PROP-009 | P0 | Axis Range 및 Scale |
| REQ-PROP-010 | P0 | Legend |
| REQ-PROP-011 | P0 | Tooltip |
| REQ-PROP-012 | P0 | Data Label |
| REQ-PROP-013 | P0 | Null Value 표시 정책 |
| REQ-PROP-014 | P0 | 컬럼 검색과 타입 기반 선택지 |
| REQ-PROP-015 | P0 | 차트 내부 Axis Selector |
| REQ-PROP-016 | P0 | Properties 변경의 즉시 반영 |
| REQ-FILTER-001 | P0 | Category Filter |
| REQ-FILTER-002 | P0 | Multi-select Filter |
| REQ-FILTER-003 | P0 | Search Filter |
| REQ-FILTER-004 | P0 | Numeric Range Filter |
| REQ-FILTER-005 | P0 | Date Range Filter |
| REQ-FILTER-006 | P0 | Reset Filter |
| REQ-FILTER-007 | P0 | Filtering Scheme |
| REQ-FILTER-008 | P0 | 시각화별 Filter 적용 범위 |
| REQ-FILTER-009 | P0 | 필터 결과와 건수 표시 |
| REQ-FILTER-010 | P0 | 연관 시각화 자동 갱신 |
| REQ-MARK-001 | P0 | 단일 선택 |
| REQ-MARK-002 | P0 | 다중 선택 |
| REQ-MARK-003 | P0 | 차트 클릭 |
| REQ-MARK-004 | P0 | Brush Selection |
| REQ-MARK-005 | P0 | Marking Scheme |
| REQ-MARK-006 | P0 | 선택 시각 강조 |
| REQ-MARK-007 | P0 | Cross Visualization Highlighting |
| REQ-MARK-008 | P0 | Limit Data by Marking |
| REQ-MARK-009 | P0 | Clear Marking |
| REQ-MARK-010 | P0 | 선택 원천 데이터 확인 |
| REQ-MARK-011 | P0 | 선택 데이터 내보내기 |
| REQ-MARK-012 | P0 | 테이블 직접 선택 및 차트 연동 |
| REQ-MARK-013 | P0 | 집계 요소와 원천 행의 연결 |
| REQ-DOC-001 | P0 | 분석 문서 생성 |
| REQ-DOC-002 | P0 | 분석 문서 저장 |
| REQ-DOC-003 | P0 | 분석 문서 복제 |
| REQ-DOC-004 | P0 | 분석 상태 복원 |
| REQ-DOC-005 | P0 | 페이지 및 시각화 설정 저장 |
| REQ-DOC-006 | P0 | Filter·Marking·Property 상태 저장 정책 |
| REQ-DOC-007 | P0 | 문서 JSON Export / Import |
| REQ-DOC-008 | P0 | 문서 Schema Version 관리 |
| REQ-SEC-001 | P0 | 사용자별 문서 및 세션 분리 |
| REQ-SEC-002 | P0 | 사용자 간 분석 상태 격리 |
| REQ-SEC-003 | P0 | 데이터·컬럼 접근 범위 서버 검증 |
| REQ-SEC-004 | P0 | 동시 수정 충돌 방지 |
| REQ-SEC-005 | P0 | 권한 없는 문서·데이터 접근 방지 |
| REQ-SEC-006 | P0 | Expression eval/exec 금지 및 허용 AST·함수 검증 |
| REQ-SEC-007 | P0 | SQL 리터럴 바인딩과 식별자 허용 목록 |
| REQ-SEC-008 | P0 | 파일 업로드 크기·형식·경로 검증 |
| REQ-SEC-009 | P0 | 환경 변수 또는 Secret Store |
| REQ-SEC-010 | P0 | Query Timeout 및 Resource Limit |
| REQ-SEC-011 | P0 | Python Data Function 임의 실행 차단 |
| REQ-SEC-012 | P0 | 상위 연동 서비스의 위임 자격 증명 검증 |
| REQ-UX-001 | P0 | 상단 Application Menu 및 관리 Toolbar |
| REQ-UX-002 | P0 | 좌측 Data/Filter, 중앙 Workspace, 우측 Properties, 하단 Page Tab 및 Status Bar |
| REQ-UX-003 | P0 | 다중 선택 및 Keyboard Shortcut |
| REQ-UX-004 | P0 | Loading·Empty·Error 상태 |
| REQ-UX-005 | P0 | 선택 상태 및 분석 범위 표시 |
| REQ-UX-006 | P0 | Compact Layout 및 디자인 토큰 |
| REQ-UX-007 | P0 | 키보드 접근성과 명암 대비 |
| REQ-UX-008 | P0 | Light/Dark 확장 설계 및 작은 화면 기본 접근성 |
| REQ-UX-009 | P0 | 합성 데이터 Overview Page |
| REQ-UX-010 | P0 | 합성 데이터 Trend Analysis Page |
| REQ-UX-011 | P0 | 합성 데이터 Detail Analysis Page |
| REQ-UX-012 | P0 | 합성 데이터 Data Exploration Page |
| REQ-UX-013 | P0 | 예제 앱 API 연결 및 축·집계·필터·선택·저장 검증 |
| REQ-ARCH-001 | P0 | React, TypeScript, Vite 및 FastAPI |
| REQ-ARCH-002 | P0 | Modular Monolith 후보 검토 및 책임 분리 |
| REQ-ARCH-003 | P0 | 버전형 자체 메타데이터 모델 |
| REQ-ARCH-004 | P0 | 차트 Adapter 및 Query Engine 교체 인터페이스 |
| REQ-ARCH-005 | P0 | OpenAPI 계약과 Frontend Type Generation 검토 |
| REQ-ARCH-006 | P0 | 메타데이터와 분석 저장소 논리 분리 |
| REQ-ARCH-007 | P0 | 대량 원천 행 브라우저 전송 방지 |
| REQ-ARCH-008 | P0 | 네트워크 의존성과 운영 위험 검토 |
| REQ-ARCH-009 | P0 | 상태 및 서버 상태 기술 비교 |
| REQ-PERF-001 | P0 | 100,000·1,000,000·10,000,000행 초기 로드와 Group By/Aggregation |
| REQ-PERF-002 | P0 | Filter·Cross Filtering·Pivot 응답 측정 |
| REQ-PERF-003 | P0 | 메모리·API Payload·브라우저 렌더링 측정 |
| REQ-PERF-004 | P0 | 동시 사용자 및 Cold/Warm 비교 |
| REQ-PERF-005 | P0 | 측정 환경·버전·반복·p50/p95 기록 |
| REQ-PERF-006 | P0 | Pagination·Virtualization·Cancellation·Cache·Deduplication 검토 |
| REQ-PERF-007 | P0 | 사용자·정책·데이터 버전별 캐시 및 호출 지연 관측 |
| REQ-QA-001 | P0 | pytest Unit·Integration·API Contract |
| REQ-QA-002 | P0 | Vitest 및 React Testing Library 우선 검토 |
| REQ-QA-003 | P0 | Playwright 필수 20개 시나리오 |
| REQ-QA-004 | P0 | Golden Dataset 정확성 |
| REQ-QA-005 | P0 | Security Regression 및 코드 리뷰 |
| REQ-QA-006 | P0 | Visual Regression 및 실제 스크린샷 |
| REQ-QA-007 | P0 | Windows·Linux·macOS 실행 검증 |
| REQ-OPS-001 | P0 | 공개 GitHub 저장소 및 Apache-2.0 |
| REQ-OPS-002 | P0 | GitHub Actions 및 의존성·보안 검사 |
| REQ-OPS-003 | P0 | Issue·Milestone·PR 및 Branch Protection 검토 |
| REQ-OPS-004 | P0 | Conventional Commits 및 main 관리 |
| REQ-OPS-005 | P0 | npm lockfile 및 Python 요구사항 |
| REQ-OPS-006 | P0 | 한국어 문서·15개 ADR·추적성·단계별 보고 |
| REQ-OPS-007 | P0 | 15개 오픈소스 후보 코드·라이선스 조사 |
| REQ-ADV-001 | P1 | Calculated Column |
| REQ-ADV-002 | P1 | Custom Expression |
| REQ-ADV-003 | P1 | Expression 자동완성 및 타입 검증 |
| REQ-ADV-004 | P1 | Expression 실시간 오류 |
| REQ-ADV-005 | P1 | Conditional Expression |
| REQ-ADV-006 | P1 | Date / Time Function |
| REQ-ADV-007 | P1 | String Function |
| REQ-ADV-008 | P1 | Window Function |
| REQ-ADV-009 | P1 | Context-aware Aggregation |
| REQ-ADV-010 | P1 | Hierarchy |
| REQ-ADV-011 | P1 | Drill-down / Drill-up |
| REQ-ADV-012 | P1 | Trellis / Faceting |
| REQ-ADV-013 | P1 | Document Property |
| REQ-ADV-014 | P1 | Property Control |
| REQ-ADV-015 | P1 | Text Area / Rich Text Widget |
| REQ-ADV-016 | P1 | Dynamic Property Binding |
| REQ-ADV-017 | P1 | Data Relationship |
| REQ-ADV-018 | P1 | Join / Union |
| REQ-ADV-019 | P1 | Data Transformation |
| REQ-ADV-020 | P1 | Data Canvas 및 처리 흐름 |
| REQ-ADV-021 | P1 | Histogram |
| REQ-ADV-022 | P1 | Box Plot |
| REQ-ADV-023 | P1 | Heatmap |
| REQ-ADV-024 | P1 | Treemap |
| REQ-ADV-025 | P1 | Combination Chart |
| REQ-ADV-026 | P1 | Conditional Formatting |
| REQ-ADV-027 | P1 | Data Export |
| REQ-PLAT-001 | P2 | Python Data Function Registry |
| REQ-PLAT-002 | P2 | Visualization Plugin SDK |
| REQ-PLAT-003 | P2 | Widget Plugin SDK |
| REQ-PLAT-004 | P2 | DB Connector Framework |
| REQ-PLAT-005 | P2 | Scheduled Data Refresh |
| REQ-PLAT-006 | P2 | Job Execution History |
| REQ-PLAT-007 | P2 | Document Version History |
| REQ-PLAT-008 | P2 | Document Sharing |
| REQ-PLAT-009 | P2 | Authentication / SSO 확장 |
| REQ-PLAT-010 | P2 | Role-based Access Control |
| REQ-PLAT-011 | P2 | Audit Logging |
| REQ-PLAT-012 | P2 | Query Monitoring |
| REQ-PLAT-013 | P2 | Cache Management |
| REQ-PLAT-014 | P2 | Performance Dashboard |
| REQ-PLAT-015 | P2 | AI-assisted Analysis |
| REQ-PLAT-016 | P2 | Natural Language to Visualization |
| REQ-PLAT-017 | P2 | Template Gallery |
