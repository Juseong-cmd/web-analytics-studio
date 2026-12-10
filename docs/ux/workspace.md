# 분석 워크스페이스 설계 초안

상단 메뉴와 도구 모음, 왼쪽 Data·Filter, 중앙 Workspace, 오른쪽 Properties, 하단 Page Tab과 Status Bar를 배치한다. 키보드로 패널과 시각화에 접근하며 패널 접기 및 크기 조절을 제공한다.

| 페이지 | 합성 데이터 예제: 지역 에너지 사용량 |
| --- | --- |
| Overview | 사용량 KPI, 지역별 Bar, 에너지원별 Stacked Bar |
| Trend Analysis | 월별 Line, 설비 용량 대비 사용량 Scatter |
| Detail Analysis | 개별 측정 Data Table, 지역과 에너지원 Cross Table |
| Data Exploration | 컬럼 타입, 빠른 필터, 시각화 추가 도구 |

축·집계·색상 편집은 차트 헤더와 Properties에서 접근한다. Context Menu와 키보드에서 이동·크기 조절·복제 동작을 제공한다. 요청 중에는 로딩 상태를 표시하고 필터 범위, 현재 건수, 선택 건수와 오류의 복구 동작을 사용자에게 알린다. 인터랙션 계약은 ADR-0007과 ADR-0015 승인 후 확정한다.
