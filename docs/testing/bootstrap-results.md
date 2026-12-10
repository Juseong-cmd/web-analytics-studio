# 개발 기반 검증 결과

2026-12-10 macOS arm64에서 Python 3.12.16, Node.js 24.22.3, npm 11.19.1, Playwright Chromium으로 실행했다.

| 검증 | 결과 |
| --- | --- |
| 요구사항 ID 일치 및 상태 검증 | 176개 추적 |
| pytest API/OpenAPI 계약 | 1개 통과 |
| npm ci 및 npm run build | 설치, TypeScript 검사 및 Vite 빌드 성공 |
| Playwright 연결 및 503 오류 상태 | 2개 통과 |
| Python pip-audit 및 프런트엔드 npm audit | 실행 시점에 알려진 취약점 보고 0건 |

내장 Node 바이너리는 macOS에서 Vite 네이티브 모듈을 로드할 때 서명 팀 불일치가 발생했다. 공식 Node 배포 파일의 체크섬을 확인한 뒤 해당 바이너리로 빌드와 브라우저 테스트를 통과했다.

[React/FastAPI 실행 화면](bootstrap.png)은 개발 환경의 연결 상태를 보여준다. 제품의 필수 E2E 20개와 시각 회귀 기준선은 분석 기능 구현 이후에 검증한다.

초기 GitHub Actions에서는 Ubuntu, macOS, Windows의 설치·빌드·계약·Playwright 테스트와 Ubuntu 의존성 감사가 모두 성공했다. [GitHub Actions 실행](https://github.com/Juseong-cmd/web-analytics-studio/actions/runs/48480762260)
