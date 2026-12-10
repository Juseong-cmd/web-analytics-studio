# 분석 모델 및 의미 체계

| 모델 | 책임 |
| --- | --- |
| AnalysisDocument / AnalysisPage | ID, 스키마 버전, 리비전, 순서 있는 페이지·시각화 정의 |
| VisualizationSpec / LayoutSpec | 차트 유형, 데이터 참조, 인코딩, 페이지 내 위치와 크기 |
| DataSource / DataTable / ColumnDefinition | 파일 형식, 불변 버전, 행 식별 규칙, 타입 및 Null 허용 여부 |
| AxisSpec / AggregationSpec | 컬럼 ID, 축 범위 및 척도, 허용 집계 및 입력 타입 |
| FilterScheme / FilterSpec | 필터 그룹, 데이터 컬럼, 연산과 값, 시각화 적용 범위 |
| MarkingScheme / SelectionSpec | 테이블 버전별 선택 상태 및 원천 행 참조 |
| DocumentProperty | 문서 범위 공유 변수, 타입, 기본값 |
| QuerySpec | 데이터 버전, 축·측정값, 유형화된 필터, 선택 한정, 정렬과 페이지 제한 |

## 처리 순서

권한 검사 → 행 단위 Expression → Filtering → Limit by Marking → Group By / Aggregation → 후처리 집계 → 정렬 / Pagination. Highlighting은 표시된 그룹에 포함되는 선택 행을 계산한다. 차트 클릭은 렌더링에 사용한 버전 및 필터 스냅샷에 묶인 그룹 키를 원천 행 집합으로 해석한다.

| 경계 조건 | 기본값 |
| --- | --- |
| 빈 선택 | 활성 한정에서 0행, 한정 해제 시 전체 필터 범위 |
| Null | 별도 필터 옵션과 그룹 키. Count(field) 및 Distinct Count는 Null 제외, Count(rows)는 전체 행 |
| 동일한 내용의 중복 행 | 적재 시 서로 다른 Row ID 발급 |
| 교체·갱신 | 승인된 유일 키로만 버전 간 매핑. 유일 키가 없으면 이전 선택 무효화 |
| 다중 선택 | 단독 클릭은 대체, 수정 키 클릭은 집합 토글, 수정 키 Brush는 합집합 |
| 다른 테이블 | 승인된 관계 정의와 카디널리티 규칙이 있을 때 선택 전파 |
| 문서 JSON | 스키마 버전과 설정을 내보내고 가져오기 시 데이터 참조의 소유 범위를 서버에서 재검증 |

문서에는 필터 정의와 저장 시 값을 보존하며 개인 선택 집합은 세션에 둔다. Clear Marking은 개인 선택과 해당 선택 한정을 함께 해제한다. 외부 데이터셋의 일관성은 [연동 명세](federated-query.md)를 따른다.
