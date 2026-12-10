# 문서 운영과 감사 조회

REQ-PLAT-010, REQ-PLAT-011의 문서 운영 범위는 [ADR-0016](../adr/0016.md)을 따른다. PostgreSQL 배포에서 상위 플랫폼의 검증된 그룹을 사용한다. 서버 설정에 그룹 이름을 지정한다. 역할별 그룹 이름은 서로 다르게 설정한다. 기존 소유자·편집자·조회자 권한 검증을 그대로 적용한다.

| 권한 | 요청 | 결과 |
| --- | --- | --- |
| 운영자 | `GET /api/v1/admin/documents/{id}` | 동일 발급자의 소유자 식별자, 문서 리비전 및 명시적 공유 |
| 운영자 | `POST /api/v1/admin/documents/{id}/transfer` | 대상 식별자, 기존 소유자, 리비전과 사유 코드를 확인한 뒤 소유권 이관과 새 리비전을 기록 |
| 운영자 | `POST /api/v1/admin/documents/{id}/revoke-share` | 종류와 대상을 확인해 지정한 공유를 회수 |
| 감사 조회자 | `GET /api/v1/admin/document-events` | 발급자 범위의 공유 부여·회수와 소유권 변경을 커서 기반으로 조회 |

운영·감사 역할에 문서 본문, 원본 및 내보내기 권한이 포함되지 않는다. 이관 대상은 데이터셋 접근 등록 또는 문서 소유 기록으로 알려진 동일 발급자 계정이며 현재 문서에 사용된 데이터셋과 컬럼의 접근 요건을 충족해야 한다. 작업자 자신으로의 이관을 금지한다. 이관은 기존 명시적 공유를 보존하고 기존 소유자의 암묵적 소유권을 제거한다. 이관 검증과 변경은 문서 행을 잠근 상태에서 수행한다.

공유 회수에서 대상 공유가 이미 없으면 HTTP 204를 반환하고 이벤트를 추가하지 않는다. 기록은 사유 코드(`offboarding`, `team_change`, `access_cleanup`, `other`)만 받는다. 사용자 입력 설명, 문서 데이터 및 분석 결과는 감사 조회 응답에 포함하지 않는다. 감사 응답은 한 번에 최대 100행을 반환하며, `before`에 마지막 행의 `sequence`를 전달하면 이전 페이지를 조회한다.

## 입력 예

이관 요청의 본문 예시다. `expected_owner`와 `expected_revision`은 현재 관리 조회 결과에 맞춘다.

```json
{
  "new_owner": "synthetic-recipient",
  "expected_owner": "synthetic-owner",
  "expected_revision": 1,
  "reason": "offboarding"
}
```

공유 회수의 본문은 `{"kind":"user","target":"synthetic-viewer","reason":"access_cleanup"}` 형식이다. 관리 조회 결과에 문서 제목과 분석 정의를 포함하지 않는다.
