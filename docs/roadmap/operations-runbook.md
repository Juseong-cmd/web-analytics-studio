# 운영 점검과 복구 절차

## 장애 감지

| 신호 | 수집 및 확인 방법 |
| --- | --- |
| 프로세스 생존 | `GET /api/health`의 HTTP 상태. |
| 서비스 준비 | `GET /api/ready`의 HTTP 상태. 구성된 PostgreSQL 문서 테이블과 파일 볼륨의 여유 공간 및 쓰기를 확인한다. `WAS_UPLOAD_MIN_FREE_BYTES`의 기본값은 64 MiB다. |
| 조회 실패 및 지연 | 운영 로그의 `request_finished` 이벤트를 API 이름별로 집계한다. `executeQuery`와 `queryRows`의 상태 및 `duration_ms`에 경보를 설정한다. |
| 준비 상태의 장애 원인 | `readiness_failed` 이벤트의 `component` 및 `error_type`. 외부 조회 실패는 쿼리 엔진 로그와 API의 503 응답을 함께 본다. |

상위 플랫폼이 준비 상태 프로브와 로그 경보를 수집한다. 예를 들어 준비 상태 연속 세 번 실패, 5분간 조회 5xx 비율 상승, 조회 p95 증가를 기준으로 시작하고 실제 운영 데이터에 맞춘다. 준비 상태 결과는 프로세스에서 3초간 재사용한다. 헬스 체크의 요청 간격과 데드라인은 운영 플랫폼에서 관리한다. 민감한 쿼리 문자열이 기본 액세스 로그에 기록되는 것을 피하려면 운영 Uvicorn에 `--no-access-log`를 적용하고 구조화된 운영 로그를 수집한다. 게이트웨이 로그에 동일한 정책을 적용한다.

## 백업 및 복구

PostgreSQL 서버와 호환되는 `pg_dump`, `pg_restore`를 설치하고 PATH에 추가한다. 필요하면 `--bin-dir`로 실행 파일 디렉터리를 지정한다. 외부 Secret Store가 원본 DSN을 `WAS_POSTGRES_DSN`에, 복구 대상 DSN을 `WAS_RESTORE_POSTGRES_DSN`에 주입한다. 소스와 대상에는 별도 데이터베이스를 사용한다. 복구 SQL을 실행하므로 운영자가 검증한 신뢰 가능한 백업을 사용한다.

1. 서비스의 쓰기 프로세스와 외부 갱신 호출을 중지한다.
2. 파일 루트 밖의 새 디렉터리를 선택해 백업을 만들고 검증한다.
3. 서비스 쓰기를 재개한다. 백업은 운영 저장소에 별도 보관한다.
4. 복구 연습은 빈 PostgreSQL 데이터베이스와 아직 존재하지 않는 업로드 경로에서 실행한다.
5. 복구 구성으로 서비스를 시작하고 준비 상태, 문서 열기, 원천 파일 집계, 갱신 이력, 공유 권한을 확인한다.

```sh
python scripts/operations_backup.py create ./backups/backup-001 --upload-root ./runtime-data/uploads
python scripts/operations_backup.py verify ./backups/backup-001
python scripts/operations_backup.py restore ./backups/backup-001 --upload-root ./runtime-data/recovered-uploads
```

해시 검증은 손상과 인벤토리 불일치를 발견한다. 백업 보관소 권한, 암호화, 백업 주기와 삭제 정책은 배포 환경에서 관리한다. 프로세스 또는 호스트가 복구 도중 종료되면 불완전한 대상으로 트래픽을 열기 전에 DB와 업로드 양쪽을 점검한다. 재시도 때는 빈 DB와 신규 볼륨 경로를 다시 선택한다. 이전 릴리스 롤백은 복구와 독립적으로 실행하고, 문서·데이터 스키마 호환을 점검한다.

## 데이터 최신성과 실행 이력

- 파일 데이터 원본 및 이전 버전에서 **Data freshness**를 열 수 있다. 분석에 사용 중인 버전의 발행 시각, 최신 성공 시각, 최근 20건의 시도 상태를 표시한다. 최신 파일이 발행된 후 **Use latest snapshot**으로 참조 버전을 바꾼다.
- 외부 오케스트레이터가 파일을 갱신할 경우 기존 인증 방법으로 `POST /api/v1/datasets/upload`를 호출하고 `X-Refresh-Dataset`에 소유한 기존 데이터셋을 넣는다. 입력 거절 상태는 형식을 수정해 다시 실행한다. 응답이 유실된 경우 `GET /api/v1/datasets/{id}/refresh-history`에서 성공 여부를 확인하고 새 실행을 결정한다.
- 성공 기록이 쓰이기 전에 중단됐어도 파일 스냅샷이 발행됐으면 성공을 복원한다. 시작 상태만 남고 발행된 스냅샷이 없는 건은 운영 로그와 스케줄러 실행 이력에서 확인한다. 최신 외부 원천 시점은 등록의 선택적인 `source_as_of`에 시간대 포함 타임스탬프로 전달한다.

## 문서 운영자와 감사 조회자

외부 연계의 서명된 그룹 클레임을 사용한다. 배포 설정 파일에서 아래 키를 추가하고 상위 플랫폼에서 해당 그룹을 운영한다. 예시 그룹 이름은 배포 환경의 실제 그룹과 맞춘다. 문서 운영 기능을 활성화하려면 PostgreSQL이 필요하다.

```json
{
  "groups_claim": "groups",
  "document_operator_group": "analytics-document-operators",
  "document_auditor_group": "analytics-document-auditors"
}
```

운영자는 문서 링크의 UUID로 관리 정보를 조회하고, 확인한 소유자와 리비전을 이관 요청에 넣는다. 감사 조회자는 발급자 단위 이벤트를 검토한다. 인증 자격은 상위 플랫폼이 발급한 짧은 수명의 액세스 토큰을 사용한다. 경로와 본문 예시는 [문서 운영 계약](../specifications/document-operations.md)에 있다.
