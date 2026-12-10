# 테스트 전략

개발 환경에서는 pytest로 OpenAPI 응답과 실제 API를 대조하고, Playwright로 실행한 FastAPI 응답이 화면에 반영되는지 검증한다. 제품 구현 시 Unit, Integration, Contract, Golden, Security Regression, Visual Regression을 요구사항에 연결한다.

| E2E ID | 검사할 데이터와 결과 |
| --- | --- |
| E2E-01 | 초기 Workspace와 현재 페이지의 조회 결과 |
| E2E-02 | 합성 데이터 스키마와 원천 행 수 |
| E2E-03 | CSV 컬럼 타입, Null 및 미리보기 |
| E2E-04 | 시각화 생성 후 문서 스펙과 쿼리 결과 |
| E2E-05 | X/Y 변경에 맞는 그룹과 측정값 |
| E2E-06 | 집계 변경 후 수동 계산과 일치 |
| E2E-07 | Color By 변경 시 시리즈별 집계 |
| E2E-08 | 필터에 따른 관련 시각화의 공통 분석 범위 |
| E2E-09 | 차트 클릭과 원천 Row ID |
| E2E-10 | 다중 선택의 결과 집합 |
| E2E-11 | Limit 적용 후 집계·건수 |
| E2E-12 | 선택 초기화 후 이전 범위 복원 |
| E2E-13 | Cross Table 셀과 합계 |
| E2E-14 | 드래그와 Resize가 저장된 위치·크기에 반영 |
| E2E-15 | Page 추가·삭제 후 스펙과 활성 페이지 |
| E2E-16 | 저장 후 서버 리비전과 문서 스펙 |
| E2E-17 | 새로고침 후 저장된 결과 및 설정 |
| E2E-18 | Undo/Redo 전후 스펙과 집계 |
| E2E-19 | 잘못된 입력의 오류와 데이터 보존 |
| E2E-20 | 두 세션의 문서·데이터·선택 접근 격리 |

Golden 데이터에는 내용이 같은 행 두 개, Null 측정값과 범주, 겹치는 범주를 포함한다. Sum·Avg·Count·Min·Max·Distinct Count, 그룹 및 피벗, 필터 전후 결과, Row ID 집합과 사용자 격리를 검증한다.
