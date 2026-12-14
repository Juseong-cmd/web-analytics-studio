# 분석 워크스페이스 UI·UX 명세

분석 문서의 페이지 탭은 캔버스를 전환한다. 데이터 원본, 계산, 필터, 표시 방식 같은 편집 도구는 모든 페이지에서 현재 선택한 시각화에 맞춰 표시한다. 문서마다 페이지 이름과 내용을 저장한다.

## 화면 배치

```mermaid
flowchart TB
    Header["앱 헤더 · 데모 연결"] --> Tools["상단 툴바 · 문서 / 데이터 / 선택 및 보기"]
    Tools --> Status["공유 패널 · 문서 알림"]
    Status --> Body
    subgraph Body["편집 화면"]
        direction LR
        Data["왼쪽 · 데이터와 필터"] --- Canvas["중앙 · 시각화 캔버스"] --- Properties["오른쪽 · 시각화 속성"]
    end
    Body --> Pages["하단 · 페이지 탭과 페이지 편집"]
    Pages --> Footer["상태 표시줄"]
```

| 위치 | 영역 | 포함 기능 |
| --- | --- | --- |
| 화면 상단 | 앱 헤더 | 제품명과 `Service status` 링크. 합성 데모는 연결 입력을 함께 표시한다. |
| 워크스페이스 상단 | `Analysis tools` | 문서 제목, 열기, 새 문서, 예제, 저장, 복제, JSON 내보내기·가져오기, 공유, 버전 복원 |
| 워크스페이스 상단 | `Data tools`, `Selection and view tools` | 파일 등록·교체·갱신, 마킹 스킴, 시각화 추가, Undo/Redo, 패널 토글, 전체 화면 |
| 툴바 아래 | 공유 및 문서 상태 | 공유 인라인 패널, 저장·복원 결과, 미저장 변경, 오류 |
| 왼쪽 | `Data and filters` | 활성 시각화의 데이터 원본, 갱신 정보, 함수 레지스트리, Data Canvas, 타입 변환, 필터, 문서 프로퍼티 |
| 중앙 | 시각화 캔버스 | 현재 페이지의 차트·표·텍스트, 시각화 헤더, 축 빠른 편집, 마킹 및 결과 조회 |
| 오른쪽 | `Query properties` | 활성 시각화의 타입, 컬럼 검색, 집계·축·색·크기·모양, 계산·표현식, 시각화 표시 옵션, 데이터 관계 |
| 캔버스 아래 | `Analysis pages` | 왼쪽 `Page tabs`에서 페이지를 전환하며 활성 탭은 밑줄과 배경으로 표시한다. 오른쪽 `Manage pages`에 추가, 이름 변경, 삭제를 배치한다. |
| 화면 하단 | 상태 표시줄 | 문서 페이지 수, 현재 페이지 시각화 수, 마킹 스킴, 문서 리비전과 역할 |

데스크톱에서는 편집 패널을 좌우에 배치한다. 950px 이하에서 두 패널을 열면 Data 영역이 캔버스 위로 이동하고, 640px 이하에서는 한 열로 배치한다. 우측 패널 폭은 170–300px 범위에서 조절하고 같은 브라우저에서 복원한다. 필드와 버튼은 키보드로 접근할 수 있다.

1920×1080을 데스크톱 검증 기준으로 사용한다. 뷰포트가 1600×900 이상이면 화면의 가로 폭을 사용하고 편집 본문 안에서 스크롤한다. 툴바, 페이지 탭 및 상태 표시줄은 작업 영역과 함께 같은 뷰포트에 배치한다. 긴 분석 페이지는 본문을 스크롤해 아래 시각화를 확인한다.

## 디자인 시스템

공용 [Web Design System 카탈로그](https://juseong-cmd.github.io/web-design-system/)의 표면, 시각적 위계와 상태 표현을 참고해 워크스페이스 전용 의미 토큰을 적용한다. 차트 및 속성은 흰색 표면, 캔버스는 한 단계 낮은 배경을 사용한다. 저장·시각화 추가처럼 작업을 진행시키는 버튼은 채우고, 보조 명령은 윤곽선, 삭제는 위험색으로 표현한다. 탭, 선택한 시각화, 포커스, 비활성은 배경·테두리·텍스트로 각각 구별한다. 분석 UI의 입력, 버튼과 레이아웃 상태는 [워크스페이스 스타일](../../frontend/src/style.css)에 정의한다. 관련 요구사항은 REQ-UX-006, REQ-UX-007이다.

## 페이지 탭

예제 문서는 `Load example workspace`로 연다. 다음 탭은 예제의 초기 구성이다. 사용자는 탭을 추가·삭제하고 각 페이지에 원하는 시각화를 배치할 수 있다.

| 탭 | 초기 배치 |
| --- | --- |
| Overview | 첫 행에 사용량 KPI와 지역별 Bar, 다음 행 전체 폭에 에너지원별 Stacked Bar |
| Trend Analysis | 월별 Line과 용량 대비 사용량 Scatter |
| Detail Analysis | 지역×에너지원 Cross Table과 원천 행 Data Table |
| Data Exploration | 에너지원 비중 Donut과 지역별 요약 Table. 컬럼·필터·함수 등의 분석 도구는 공용 패널에 있다. |

## 인터랙션 계약

| 진입점 | 화면 반응 | 상태와 결과 |
| --- | --- | --- |
| `Open analysis`, `New analysis`, `Load example workspace` | 같은 화면에서 현재 문서를 전환한다. | 저장 문서를 열거나 새 초안을 만든다. 현재 미저장 변경을 교체할 수 있다. |
| `Save analysis`, `Duplicate analysis` | 인라인 작업이다. 결과 또는 오류를 상단에 표시한다. | 새 문서나 리비전을 저장한다. 복제는 별도 문서를 만든다. |
| `Version history` → `Restore as draft` | 버전 선택 후 현재 편집 초안에 적용한다. | `Save analysis`로 새 리비전을 커밋한다. |
| `Share analysis` | 툴바 아래 인라인 패널을 열거나 접는다. | 저장 문서 소유자가 접근 권한과 링크를 관리한다. |
| `Import analysis JSON`, `Upload dataset`, `Replace active data source`, `Refresh active file source` | 브라우저의 파일 선택기를 사용한다. | 파일 선택 후 검증 및 가져오기·등록·교체·갱신을 시작한다. |
| `Export JSON`, `Export results`, `Export marked rows` | 브라우저 다운로드가 시작된다. | 권한과 결과 상태에 맞는 JSON 또는 CSV를 받는다. |
| 페이지 탭, `Add page`, `Page name` | 클릭으로 탭을 전환하고 새 페이지를 즉시 선택한다. 이름은 제자리에서 편집한다. | 추가·이름 변경은 초안에 반영된다. |
| `Delete page` | 페이지 이름을 표시하는 확인 모달을 연다. `Cancel` 또는 Esc로 닫고 `Delete page`로 확인한다. | 확인 전 페이지를 유지한다. 확인하면 초안에서 제거하고 남은 첫 페이지를 표시한다. Undo로 복원할 수 있다. 마지막 페이지는 삭제할 수 없다. |
| `Add visualization`, 시각화 헤더의 `Edit` | 새 기본 Bar를 추가하거나 활성 시각화를 바꾼다. | 좌우 패널과 축 편집기가 선택한 시각화에 맞춰 갱신된다. |
| `Visualization actions`, 시각화 헤더 우클릭 | 헤더 안의 접이식 액션을 펼친다. | 순서 이동, 폭·높이 조절, 복제, 삭제는 초안을 바로 변경한다. 헤더의 `Edit` 버튼을 드래그해 순서를 바꿀 수도 있다. |
| `Chart X axis`, `Chart Y axis`, `Query properties` | 제자리에서 편집하며 유효한 설정으로 분석을 갱신한다. | 값은 활성 시각화 설정에 반영된다. 차트 종류와 집계에 따라 노출되는 필드가 다르다. |
| 필터, `Filtering scheme`, `Document properties`, `Data relationship` | 좌우 패널에서 편집한다. | 필터·프로퍼티·관계 설정에 따라 해당 시각화 및 연동된 결과를 갱신한다. |
| `Data canvas`, `Data freshness`, `Column data type`, `Data functions` | 왼쪽 패널에서 해당 섹션을 펼친다. | Data Canvas는 현재 원본과 입력 계보를 목록으로 표시한다. 로컬 파일은 조인·Union·컬럼 선택·행 필터로 새 스냅샷을 만들 수 있다. 함수 실행 후 `Visualize function result`로 결과 차트를 추가한다. 독립 Data Canvas 제안은 [ADR-0018](../adr/0018.md)에 기록한다. |
| 차트·표의 마킹, `Brush selection`, `Limit to marking`, `Clear marking`, `Preview source rows` | 차트와 표가 제자리에서 바뀐다. 원천 행은 시각화 안에 표시한다. | 선택은 스킴과 데이터셋별 세션 상태다. 지원되는 차트에서 Ctrl/Cmd로 선택을 추가하고 범위 제한으로 조회를 좁힌다. |
| `Hide data panel`, `Hide properties`, `Toggle fullscreen`, `Undo`, `Redo` | 패널 레이아웃, 브라우저 전체 화면 또는 초안 상태를 변경한다. | Ctrl/Cmd+Z와 Ctrl/Cmd+Shift+Z는 입력 필드 밖에서 Undo/Redo를 실행한다. |

조회 중, 빈 결과, 오류와 잠긴 시각화는 해당 위치에서 표시한다. 보기 권한만 있으면 편집 도구를 숨기거나 비활성화한다. 다운로드와 원천 행 조회는 현재 권한과 데이터 지원 범위를 따른다.

## 구현 및 검증 범위

- 화면 동작과 페이지 전환은 [워크스페이스 구현](../../frontend/src/analysis/AnalysisEditor.tsx) 및 [Playwright 시나리오](../../e2e/workspace.spec.ts)를 기준으로 관리한다. 관련 요구사항은 REQ-UX-001~013, REQ-WORK-002, REQ-WORK-009~013이다. [합성 예제 실행 화면](../testing/workspace-example.png)
- 별도 앱 드롭다운 메뉴, 좌측 패널 폭 조절, 다크 테마 전환은 현재 미구현이다. 좌우 패널 접기, 우측 폭 조절, 작은 화면 재배치는 구현돼 있다.
- 기능을 추가할 때 이 문서에 접근 위치, 활성화 조건, 클릭 후 UI, 초안·저장·세션에 미치는 영향을 함께 기록한다.
