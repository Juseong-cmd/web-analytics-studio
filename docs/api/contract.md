# API 계약

## 제공 중

| 요청 | 응답 | 사용처 |
| --- | --- | --- |
| GET /api/health | 200, JSON `{"status":"ok"}` | 개발 환경 연결 검증 |
| GET /openapi.json | OpenAPI JSON | API 및 응답 스키마 조회 |

FastAPI가 제공하는 OpenAPI에서 필드 타입과 오류 계약을 확인할 수 있다. Type Generation 검토는 [ADR-0010](../adr/0010.md)에 기록한다.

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
| GET /api/v1/documents, POST /api/v1/documents | 열람 가능한 문서 목록 및 신규 문서·복제·임포트 저장 |
| GET /api/v1/documents/{id}, PUT /api/v1/documents/{id} | 문서 및 ETag 읽기, `If-Match: "1"` 형태의 리비전과 함께 저장 |
| GET /api/v1/documents/{id}/revisions | 소유자와 편집자에게 허용되는 최근 리비전 목록 |
| GET /api/v1/documents/{id}/revisions/{revision} | 이전 스냅샷 읽기. 복원은 이 스냅샷을 현재 ETag로 다시 저장 |
| POST /api/v1/datasets/upload | 바이너리 파일 본문과 `X-Dataset-Name` 및 `X-Dataset-Format` 헤더로 파일 등록 |
| POST /api/v1/datasets/{id}/type | 업로드 소스의 지정 컬럼을 변환하여 새 버전 등록 |
| POST /api/v1/datasets/transform | 소유한 두 파일 스냅샷의 Inner/Left Join 및 Union All |
| POST /api/v1/rows | `query`와 선택적인 그룹·열 키, `expected_revision`, `offset`·`limit`에 따라 원천 행 조회 |

원천 행 선택 가능한 집계 응답은 `source_revision`을 반환한다. 제한 집계에는 `selection`의 `revision` 및 원천 행 ID 배열을 전달한다. 리비전 불일치는 422, 외부 데이터 무권한은 404, 저장 ETag 누락은 428, 저장 리비전 충돌은 412다. 원천 행과 문서 응답은 인증 및 현재 문서 권한과 호출자 데이터셋 접근 범위를 확인한다.

## 계산식과 공유

| 요청 | 동작 |
| --- | --- |
| POST /api/v1/expressions/check | 검증된 데이터셋에서 수식 타입, 함수 제안 또는 오류 위치 반환 |
| POST /api/v1/query | `calculations`, `expression`, `distribution`, `comparison_measure`, `pivot_totals`에 따른 결과 계산 |
| GET /api/v1/documents/{id}/shares | 소유자에게 사용자·그룹별 역할과 내보내기 권한 반환 |
| PUT /api/v1/documents/{id}/shares | 소유자가 `kind`, `target`, `role`, 선택적인 `allow_export` 지정. 성공 시 204 |
| DELETE /api/v1/documents/{id}/shares?kind=user&target=example | 소유자가 동일 공유 대상의 권한 회수. 성공 시 204 |
| GET /api/v1/documents/{id}/export | 내보내기 권한과 전체 데이터셋 접근을 확인한 뒤 저장된 분석 JSON 반환 |

문서 조회의 `access`는 실제 편집·내보내기 가능 여부, `locked`는 제한된 위젯의 페이지 ID와 위치를 반환한다. 권한이 없는 문서는 404를, 읽을 수 있는 문서의 금지된 동작은 403을 반환한다. 문서 컨텍스트 조회는 `X-Analysis-Document`에 문서 ID를 전송한다. 문서 ACL을 확인한 후 호출자 데이터셋 권한과 캐시 경계를 적용한다. [상세 계약](../specifications/advanced-analysis-collaboration.md)


## 운영

| 요청 | 동작 |
| --- | --- |
| GET /api/ready | 구성된 문서·업로드 저장소의 준비 상태. HTTP 200 또는 503 |
| GET /api/v1/datasets/{id}/refresh-history | 소유한 파일의 현재 버전, 최신 성공 갱신 및 최근 20개 실행 |
| POST /api/v1/datasets/upload | 기존 호환 파일 갱신에는 `X-Refresh-Dataset`으로 소유한 데이터셋 ID를 전달 |

운영 절차와 배포 책임은 [운영 절차](../roadmap/operations-runbook.md)에 기록한다.

## 데이터 함수

- `GET /api/v1/data-functions`는 활성화된 서버에서 검토된 함수의 ID·버전, 타입 및 런타임 가용성을 반환한다.
- `POST /api/v1/data-functions/{id}/runs`는 `version`, `dataset_id`, `inputs` 컬럼 매핑, 선택적인 수치 `parameters` 및 `filters`를 받는다. 성공 시 HTTP 201과 호출자 소유의 새 데이터셋 정보를 반환한다. 외부 조회 원본은 403, 없는 런타임과 작업 슬롯 부족은 503이다. [실행 계약](../specifications/data-functions.md)
