# 시스템 아키텍처

React·TypeScript·Vite와 FastAPI는 확정된 기술 스택이다. 분석 경계와 저장 구조는 아래와 같다. 운영에서는 FastAPI가 빌드된 프런트엔드와 API를 같은 출처에서 제공할 수 있다.

```mermaid
flowchart LR
  UI[React Application Shell] --> API[FastAPI API Layer]
  API --> APP[Application Services]
  APP --> AUTH[Authorization]
  APP --> DOC[Document Service]
  APP --> DATA[Data Source Manager]
  APP --> PLAN[Query Planner]
  PLAN --> EXEC[Engine Adapter]
  EXEC --> AREPO[(분석 데이터)]
  DOC --> MREPO[(문서 메타데이터)]
  DATA --> AREPO
  APP --> OBS[Observability]
```

프런트엔드는 Workspace, Renderer Registry, Properties, Data Source, Filter, Marking, Document, Expression Editor, API Client 및 분석 상태를 독립 모듈로 둔다. 서버의 Filter·Selection·Expression 모듈은 타입 있는 QuerySpec을 Query Planner에 전달한다. Planner는 권한 검증 이후 접근 가능한 컬럼과 테이블만 실행 계획에 포함한다.

```mermaid
flowchart TD
  Upload[파일 입력] --> Validate[형식 및 크기 검증]
  Validate --> Snapshot[불변 데이터 버전 후보]
  Snapshot --> Plan[인가된 쿼리 계획]
  Plan --> Aggregate[정렬·집계·페이지 제한]
  Aggregate --> Render[응답에서 Adapter로 렌더링]
```

```mermaid
stateDiagram-v2
  Saved --> Dirty: 사용자 편집
  Dirty --> Saving: 저장
  Saving --> Saved: 현재 리비전 일치
  Saving --> Conflict: 리비전 충돌
  Saving --> Dirty: 일시 오류
  Conflict --> Dirty: 사용자 변경 조정
```

```mermaid
sequenceDiagram
  participant UI as 브라우저
  participant API as API
  participant ACL as 권한 검사
  participant E as Query Engine
  UI->>API: QuerySpec과 리소스 식별자
  API->>ACL: 세션 및 소유 범위 확인
  ACL-->>API: 승인된 데이터 버전과 컬럼
  API->>E: 검증된 실행 계획
  E-->>API: 집계 및 선택 참조
  API-->>UI: 결과와 원천 행 건수
```

## 외부 조회와 사용자 경계

분석 서비스의 Query Planner는 데이터셋 등록 정보에 따라 외부 Impala Adapter 또는 로컬 DuckDB Adapter를 선택한다. 문서 리비전과 사용자 소유권은 PostgreSQL 메타데이터의 책임이다. 상위 서비스가 수행한 인증은 별도 자격 증명 검증 경계를 통과한다. [상세 연동 명세](../specifications/federated-query.md)

## 편집 및 저장 구현

브라우저의 분석 문서가 페이지와 시각화, 필터, 차트 표시 상태를 관리한다. API는 사용자·리비전을 조건으로 현재 문서와 이력 스냅샷을 PostgreSQL에 원자적으로 저장한다. 업로드는 소유자 경로의 불변 Parquet 스냅샷으로 정규화된다. Impala와 로컬 DuckDB 조회는 구조화된 분석 계약을 사용한다. [상세 계약](../specifications/workspace-persistence.md)

## 관계의 필터·Marking 흐름

```mermaid
sequenceDiagram
  participant UI as 워크스페이스
  participant API as 분석 API
  participant Q as Query Service
  UI->>API: 대상 쿼리 및 원본 필터·선택
  API->>API: 문서와 두 데이터셋의 컬럼 인가
  API->>Q: 원본 키별 집계 및 제한 확인
  Q-->>API: 타입이 확인된 키 집합
  API->>Q: 대상 키 조건과 원천 범위로 집계
  Q-->>UI: 대상 결과 또는 범위 오류
```

스냅샷의 재적재는 호환 컬럼을 검증한 후 새 버전에 발행한다. 원래 문서 리비전은 기존 스냅샷을 계속 참조한다. [P0·P1 명세](../specifications/p1-release.md) · [배포 절차](../roadmap/deploy-p1.md)
