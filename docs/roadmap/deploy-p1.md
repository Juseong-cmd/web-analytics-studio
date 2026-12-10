# P0·P1 배포 절차

## 준비

Python 3.12와 Node.js 24를 사용한다. 공개 소스와 잠금 파일로 빌드한다. 상위 플랫폼이 분석 서비스의 엔드포인트로 트래픽을 전달하며 API에 서명된 위임 자격 증명을 제공한다. 실행 방식은 [외부 연계 계약](../specifications/federated-query.md)에 설명한다.

```sh
python -m pip install -r backend/requirements.txt -r backend/requirements-impala.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

| 설정 | 제공 방식 |
| --- | --- |
| `WAS_FRONTEND_DIST` | 절대 또는 실행 디렉터리 기준의 `frontend/dist` 경로. 런타임은 빌드된 HTML과 assets를 API와 같은 출처에서 제공한다. |
| `WAS_POSTGRES_DSN` | 영속 PostgreSQL 문서 메타데이터 연결. 최초 실행에서 문서·버전·공유·감사 테이블을 초기화한다. |
| `WAS_UPLOAD_ROOT` | 서비스를 시작하기 전에 준비한 쓰기 가능한 영속 경로. 파일 스냅샷은 사용자별 해시 경로에 저장한다. 단일 운영 인스턴스에서 로컬 파일과 메타데이터의 수명 주기를 함께 관리한다. |
| `WAS_ANALYTICS_CONFIG_FILE` | 신뢰하는 발급자, audience, JWKS, 읽기 전용 연결과 논리 데이터셋 등록. 서비스 계정 비밀 값은 외부 Secret Store에서 주입한다. |

```sh
python -m uvicorn backend.app.impala_runtime:create_impala_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

## 배포 확인

1. `GET /api/health`에서 200을 확인하고 `GET /analysis`와 브라우저의 자산 요청을 확인한다.
2. 인증 없이 `GET /api/v1/datasets`를 요청해 401을 확인한다. 운영 인계 과정에서 상위 플랫폼의 실제 위임 자격 증명으로 승인된 데이터셋의 범위를 확인한다.
3. 파일 업로드, 계산·피벗, 문서 저장과 공유 ACL을 점검한다. 프로세스 재시작 후 문서와 파일 스냅샷을 다시 열어본다.
4. PostgreSQL 백업과 파일 스냅샷의 백업을 동일한 시점에 관리한다. 이전 릴리스 파일을 별도로 보관하며 롤백에 앞서 생성된 문서와 데이터의 형식 호환성을 확인한다.

## 자원 및 검증 범위

원천 행 표는 25행 단위로 조회하고, 분석 요청과 결과·업로드 크기를 제한한다. DuckDB의 조회 실행 시한은 기본 15초다. 결과 캐시는 불변 데이터 리비전과 정책이 확인될 때 사용자 키를 포함해 사용한다. 관계는 현재 방향과 한 단계의 키 집합을 사용한다. P2의 다중 노드 캐시·관리자 역할·예약 갱신은 별도 범위이며, 가용성과 데이터 복구 목표는 배포 환경에서 확정한다.

운영 프로브, 공동 백업과 복구 검증, 파일 갱신 이력은 [운영 절차](operations-runbook.md)를 따른다.
