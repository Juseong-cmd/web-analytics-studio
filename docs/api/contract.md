# API 계약

## 제공 중

| 요청 | 응답 | 사용처 |
| --- | --- | --- |
| GET /api/health | 200, JSON `{"status":"ok"}` | 개발 환경 연결 검증 |
| GET /openapi.json | OpenAPI JSON | API 및 응답 스키마 조회 |

## 제품 API 초안

`/api/v1/sources`의 업로드·메타데이터·미리보기, `/api/v1/documents`의 생성·조회·저장·복제, `/api/v1/query`의 집계·피벗, 선택 데이터 조회·내보내기를 설계한다. 사용자 경계는 ADR-0013 승인 후 정의한다.

저장 시 `If-Match`로 리비전을 전달하고 불일치 시 412를 반환하는 방안을 검토한다. Type Generation은 백엔드 스키마를 파일로 내보내고 생성물 드리프트를 CI에서 확인하는 후보를 ADR-0010에 기록한다.

## 집계 API

| 요청 | 응답 |
| --- | --- |
| GET /api/v1/datasets | 요청 주체에 허용된 논리 데이터셋 목록 |
| POST /api/v1/query | 그룹별 키, 측정값, 건수, 결과 잘림 여부 및 응답 캐시 상태 |
| 보호 경로의 인증 또는 권한 실패 | 인증되지 않은 요청은 401, 허용 데이터셋 밖의 접근은 404 |
| 잘못된 분석 입력 | 422 |
| 쿼리 실행 자원 부족 또는 데이터 연결 실패 | 503 |

요청에는 논리 데이터셋 ID, 그룹 컬럼, 집계 방식·컬럼, 필터 목록과 응답 행 제한을 사용한다. 데이터 정책, 물리 이름과 연결 설정은 서버에서 정한다.

브라우저 JSON에서 정밀도를 유지하기 위해 Decimal 및 JavaScript 안전 정수 범위를 벗어난 그룹 키·측정값을 문자열로 전달한다. 차트의 수치 변환과 별도로 결과 표는 원래 표현을 보존한다.

## 분석 문서와 원천 데이터

| 요청 | 동작 |
| --- | --- |
| GET /api/v1/capabilities, GET /api/v1/example | 활성화된 기능과 합성 예제 문서 조회 |
| GET /api/v1/documents, POST /api/v1/documents | 소유 문서 목록 및 신규 문서·복제·임포트 저장 |
| GET /api/v1/documents/{id}, PUT /api/v1/documents/{id} | 문서 및 ETag 읽기, `If-Match: "1"` 형태의 리비전과 함께 저장 |
| GET /api/v1/documents/{id}/revisions | 소유 문서의 최근 리비전 목록 |
| GET /api/v1/documents/{id}/revisions/{revision} | 이전 스냅샷 읽기. 복원은 이 스냅샷을 현재 ETag로 다시 저장 |
| POST /api/v1/datasets/upload | 바이너리 파일 본문과 `X-Dataset-Name` 및 `X-Dataset-Format` 헤더로 파일 등록 |
| POST /api/v1/datasets/{id}/type | 업로드 소스의 지정 컬럼을 변환하여 새 버전 등록 |
| POST /api/v1/datasets/transform | 소유한 두 파일 스냅샷의 Inner/Left Join 및 Union All |
| POST /api/v1/rows | `query`와 선택적인 그룹·열 키, `expected_revision`, `offset`·`limit`에 따라 원천 행 조회 |

원천 행 선택 가능한 집계 응답은 `source_revision`을 반환한다. 제한 집계에는 `selection`의 `revision` 및 원천 행 ID 배열을 전달한다. 리비전 불일치는 422, 외부 데이터 무권한은 404, 저장 ETag 누락은 428, 저장 리비전 충돌은 412다. 원천 행과 문서 응답은 인증 및 현재 소유 범위를 확인한다.
