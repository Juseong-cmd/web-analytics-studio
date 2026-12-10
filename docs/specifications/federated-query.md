# 외부 데이터 조회와 위임 인증

## 인증 및 데이터 권한

상위 연동 서비스가 OIDC 인증을 수행하며 분석 API는 운영에서 합의된 자격 증명 계약을 검증한다. API의 신뢰 경계에서 확인한 발급자와 주체가 사용자 키다. 보호 경로에서 검증기와 권한이 구성되지 않으면 접근을 거부한다. 앱의 공개 상태 점검은 데이터 또는 사용자 상태를 반환하지 않는다.

운영 계약은 대상 서비스용 JWT access token, 서명된 위임 assertion 또는 활성 토큰 introspection 중 상위 서비스가 지원하는 방식에 맞춘다. JWT 방식에서는 토큰 유형, 발급자, 대상, 서명·허용 알고리즘, 만료와 주체를 확인한다. 원본 토큰은 로그·캐시 키에 넣지 않는다. 토큰을 Impala에 전달하는 행위는 Impala가 해당 토큰을 대상으로 발급받아 데이터 권한을 확인한다는 별도 계약이 있을 때만 설계한다. 일반 사용자 식별 헤더는 인증 증거로 사용하지 않는다. [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html)

데이터 권한은 등록된 데이터셋과 서버가 확인한 사용자를 조합해 매 요청 확인한다. 운영에서는 Impala 데이터 권한과 서비스의 데이터셋 접근 정책을 함께 적용한다. 자격 증명과 접속 설정은 배포 시 주입한다. 범용 예제에서는 로컬 합성 데이터와 명시적 테스트 자격 증명을 사용한다.

## Impala 쿼리 경계

외부 원천은 서버에 사전 등록한 Impala 테이블이나 뷰를 통해 읽는다. 요청에서는 논리 데이터셋·컬럼 ID, 그룹, 허용 집계, 구조화 필터만 받는다. SQL 식별자는 서버의 등록 규칙과 허용 목록에서 찾는다. 값은 DB-API의 매개변수에 전달한다. 외부 엔드포인트나 원천 저장소 경로는 클라이언트로 내려보내지 않는다. 업로드 및 로컬 합성 분석은 DuckDB 경계를 유지한다. PostgreSQL은 분석 문서 메타데이터용으로 유지한다.

| 응답 | 규칙 |
| --- | --- |
| 집계 | 그룹 키, 측정값, 집계 대상 원천 행 수 |
| 페이징 | 제한 행 수 + 1개를 읽어 잘림 여부 반환 |
| 필터 | 동등·범위·Null 여부, AND 결합. 같은 차원의 목록은 별도 다중 선택 계약에서 확장 |
| 마킹·피벗 | 원천 데이터의 버전/고유 키 계약과 합의된 의미를 따른다. 버전을 확보할 수 없는 외부 데이터는 동등한 스냅샷을 가정하지 않는다 |

## 지연 및 캐시

1. 필터·집계와 응답 제한을 Impala에 전달하고, 운영에서 테이블 파티션 키에 맞춘 필터를 요구할 수 있게 구성한다.
2. 데이터 버전 또는 신뢰할 수 있는 갱신 신호가 없는 외부 소스에서는 결과 캐시를 비활성화한다. 캐시 키에는 검증한 발급자·주체, 정책 리비전, 데이터셋·버전, 정규화된 QuerySpec이 들어간다. TTL은 권한 검사를 대신하지 않는다.
3. 동일 사용자·데이터 버전·쿼리에 한해 실행 중 요청을 합친다. 실패한 응답은 저장하지 않는다. 정해진 캐시 항목 수와 동시 DB 요청 한도로 메모리 및 동시성을 제한한다.
4. 서비스에서 권한 확인 후 캐시 조회 시간, DB 왕복 시간, Impala 연결·실행·fetch 시간, 적중 여부, 응답 행 수를 구분한다. 운영에서는 풀 대기, 최초 연결, Impala 프로파일의 스캔·계획·큐 비용, fetch·전송, 브라우저 렌더링을 별도 측정한다.
5. 운영 SLA는 실제 대표 테이블과 필터를 대상으로 캐시 비활성, 동일 권한의 적중, 동시 부하 상황의 p50/p95와 스캔 바이트를 측정한 후 정한다. 클러스터의 중간 결과 캐시 지원 여부는 운영 버전에서 조사한다. [Impala Query Profile](https://docs.cloudera.com/cdp-private-cloud-base/latest/impala-reference/topics/impala-profile.html) [중간 결과 캐시](https://docs.cloudera.com/cdw-runtime/cloud/tune-impala/topics/impala-intermediate-results-cache.html)

## 검증

- 같은 권한과 버전의 반복 요청은 하나의 완료 결과를 재사용한다.
- 사용자, 정책 또는 데이터 버전이 바뀌거나 TTL이 만료되면 새로 조회한다.
- 인증 및 권한 검사 실패는 DB 호출과 캐시 접근 전에 종료한다.
- 알려지지 않은 데이터셋과 컬럼, 호환되지 않는 타입, 최대 행 수를 넘는 요청을 거절한다.
- 공개 CI에서는 합성 로컬 엔진과 Impala DB-API 계약 대역을 사용한다. 운영에서는 TLS, 인증 방식, 실제 Impala 버전, 타임아웃과 취소를 별도 검증한다.

## 배포 계약 예시

현재 제공하는 배포 진입점은 RFC 9068 RS256 Bearer JWT와 인증서 검증이 활성화된 HiveServer2 TLS 소켓 조합을 지원한다. 신뢰하는 JWKS는 배포에서 파일로 주입하며 교체 시 설정을 다시 로드한다. 위임 서비스가 opaque 토큰, 서명된 assertion 또는 별도 게이트웨이 세션을 전달하는 경우 실제 계약에 맞춘 검증기가 필요하다. Impala용 자격 증명은 사용자 토큰과 별도이며, 설정에서 LDAP 또는 Kerberos(GSSAPI)를 선택한다. Kerberos는 배포 환경에 드라이버의 Kerberos 추가 의존성과 자격 증명이 필요하다.

```json
{
  "issuer": "https://issuer.example",
  "audience": "analytics-example",
  "jwks_path": "/etc/analytics-example/jwks.json",
  "impala_host": "warehouse.example",
  "impala_port": 21050,
  "impala_auth": "LDAP",
  "datasets": [
    {
      "dataset": {
        "id": "energy_readings",
        "title": "Energy readings",
        "columns": [
          {"id": "region", "kind": "text"},
          {"id": "reading_date", "kind": "date"},
          {"id": "amount", "kind": "integer"}
        ]
      },
      "relation": ["analytics", "energy_view"],
      "subjects": ["example-analyst"],
      "policy_revision": "example-1",
      "required_filter": "reading_date"
    }
  ]
}
```

등록의 `subjects`는 발급자가 서명한 `sub` 값과 매칭한다. 서비스 계정 방식에서는 각 등록 뷰가 승인된 행·열을 노출해야 한다. 대상 엔진별 사용자 인증을 위임하는 방식은 운영 계약을 확인해 연동한다.

`immutable_data_revision`이 없으면 결과 캐시를 우회한다. 이 값은 쿼리가 고정된 불변 데이터를 읽을 때만 제공한다. 갱신되는 테이블에는 정적인 버전 문자열을 부여하지 않는다. 현재 로컬 캐시는 프로세스별 최대 100개, 30초 TTL, 항목당 256 KiB 조건이며 대규모 응답은 2 MiB를 넘어가면 거절한다. DB 동시 요청은 프로세스당 4개이며, 별도 풀을 사용하기 전에는 연결을 열고 닫는 비용을 DB 왕복에 포함한다.

```sh
python -m pip install -r backend/requirements.txt -r backend/requirements-impala.txt
python -m uvicorn backend.app.impala_runtime:create_impala_app --factory
```

설정 파일은 `WAS_ANALYTICS_CONFIG_FILE`로 지정한다. LDAP 설정에서 Impala 서비스 인증 값은 `WAS_IMPALA_USER`, `WAS_IMPALA_PASSWORD`로 주입한다. 운영 배포 전 실제 전송 방식과 서버 권한, 인증서 신뢰, 토큰 수명·폐기, Impala 옵션 지원과 취소 시 자원 회수를 대조한다. [Impyla DB-API](https://github.com/cloudera/impyla/blob/master/impala/dbapi.py) [Impala 쿼리 옵션](https://docs.cloudera.com/cdp-private-cloud-base/latest/impala-sql-reference/topics/impala-query-options.html)
