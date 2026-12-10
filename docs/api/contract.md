# API 계약

## 제공 중

| 요청 | 응답 | 사용처 |
| --- | --- | --- |
| GET /api/health | 200, JSON `{"status":"ok"}` | 개발 환경 연결 검증 |
| GET /openapi.json | OpenAPI JSON | API 및 응답 스키마 조회 |

## 제품 API 초안

`/api/v1/sources`의 업로드·메타데이터·미리보기, `/api/v1/documents`의 생성·조회·저장·복제, `/api/v1/query`의 집계·피벗, 선택 데이터 조회·내보내기를 설계한다. 사용자 경계는 ADR-0013 승인 후 정의한다.

저장 시 `If-Match`로 리비전을 전달하고 불일치 시 412를 반환하는 방안을 검토한다. Type Generation은 백엔드 스키마를 파일로 내보내고 생성물 드리프트를 CI에서 확인하는 후보를 ADR-0010에 기록한다.
