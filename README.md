# Auto Grading

손글씨 시험 답안을 **OCR로 인식**하고 **AI로 자동 채점**하는 웹 서비스입니다.
**객관식부터 서술형·코딩 문제까지** 다양한 유형을 지원하며, 답안 영역 지정부터 OCR, 루브릭 기반 채점,
결과 통계까지 반복 작업을 자동화해 채점 시간을 절반으로 줄여줍니다.

## 주요 기능

- **다양한 문제 유형 지원** — 객관식, 서술형, 코딩 문제를 모두 채점
- **손글씨 OCR** — 스캔한 답안지에서 문제/답안 영역을 지정하면 손글씨 텍스트를 자동 인식
- **AI 자동 채점** — 정답 및 루브릭 기준에 따라 객관식·서술형·코딩 문제를 자동 채점
- **AI 루브릭 추천** — 문제 내용을 기반으로 채점 기준을 제안하고 코멘트 자동 작성
- **결과 통계 & CSV 내보내기** — 학생별·문항별 점수 분석과 결과 다운로드

## 기술 스택

| 영역 | 사용 기술 |
|---|---|
| Frontend | React 19, TypeScript, Vite, TanStack Query, Zustand, React Router, Konva, react-pdf, Tailwind CSS |
| Backend | FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL 16 |
| Async Jobs | Celery 5 + Redis |
| OCR / LLM | Google Document AI, Naver CLOVA OCR, Anthropic Claude |
| Storage | AWS S3 (Presigned URL 직접 업로드) |
| Observability | Prometheus, Loki, Grafana Alloy, Grafana |

## 레포 구조

```
auto-grading/
├─ server/                  # 백엔드 (FastAPI + Celery)
│  ├─ app/                  # API·서비스·리포지토리·워커 코드
│  ├─ alembic/              # DB 마이그레이션
│  ├─ monitoring/           # Prometheus / Loki / Alloy / Grafana 설정
│  ├─ scripts/              # pre-commit(black·ruff), setup.sh
│  ├─ tests/
│  ├─ docker-compose.yml    # 로컬: 앱 + 워커 + DB + Redis + 모니터링
│  └─ README.md             # 백엔드 상세 문서 (아키텍처, 채점 파이프라인)
├─ web/                     # 프론트엔드 (React + Vite)
│  ├─ src/
│  └─ README.md             # 프론트엔드 상세 문서 (화면 소개)
├─ .githooks/               # 공통 git hook (server·web 검사 분기)
└─ CLAUDE.md                # 공통 코딩 지침
```

## 시작하기

### 사전 준비

- Docker Desktop
- Node.js 20.19 이상
- Python 3.11 (로컬에서 테스트·린트를 실행할 경우)

### 1. Backend

```powershell
cd server
cp .env.example .env          # S3·OCR·Claude API 키 등 입력
docker compose up -d --build  # 앱, 워커, PostgreSQL, Redis 기동
docker compose exec app alembic upgrade head   # DB 마이그레이션
```

모니터링(Prometheus·Loki·Alloy·Grafana)은 기본으로 띄우지 않습니다. 필요하면 `docker compose --profile monitoring up -d`로 함께 띄웁니다.

> `STORAGE_BACKEND=local`은 업로드를 지원하지 않는 스텁입니다. 파일 업로드를 사용하려면 `.env`에 S3 설정이 필요합니다.

### 2. Frontend

```powershell
cd web
npm install                   # git hook(core.hooksPath=.githooks)도 함께 설정됨
cp .env.example .env.local
npm run dev
```

### 3. 로그인 (Keycloak SSO)

로그인은 [Visafe](https://github.com/clapp111/Visafe)와 함께 쓰는 Keycloak(SSO)으로 합니다. Keycloak은 Visafe `backend/compose.yaml`에 있습니다.

```powershell
cd ..\Visafe\backend
docker compose up -d keycloak  # http://localhost:8180, realm sso-demo
```

- 웹의 로그인 버튼을 누르면 Keycloak 로그인 화면으로 이동합니다. 계정은 Visafe 데모 계정(`employer@demo.visafe.test` 등, 비밀번호 `visafe-demo-1234`)과 같습니다.
- Visafe에 이미 로그인했다면 다시 입력하지 않고 바로 들어갑니다. 한쪽에서 로그아웃하면 다른 쪽도 로그아웃됩니다.
- 서버는 발급자가 Keycloak인 토큰을 공개키(JWKS, RS256)로 검증하고 `azp`가 `grading-web`인지 확인합니다. 처음 들어온 이메일은 회원으로 새로 만듭니다(소속 역할 기본값 TEACHER).
- 로컬 `docker-compose.yml`은 Keycloak 주소 기본값을 넣습니다. 컨테이너 안에서는 공개키를 `host.docker.internal:8180`에서 받습니다.

### 접속 주소

| 서비스 | 주소 |
|---|---|
| Web | http://localhost:5173 |
| API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| Keycloak | http://localhost:8180 (관리 콘솔 admin) |
| Grafana | http://localhost:3000 (admin, `--profile monitoring`) |
| Prometheus | http://localhost:9090 (`--profile monitoring`) |

## 명령어 정리

### Backend (`server/`)

| 명령어 | 설명 |
|---|---|
| `docker compose up -d --build` | 앱·워커·DB·Redis 빌드 및 기동 |
| `docker compose --profile monitoring up -d` | 모니터링 스택까지 기동 |
| `docker compose down` | 전체 스택 중지 (DB 데이터는 볼륨에 유지) |
| `docker compose logs -f app` | API 로그 확인 |
| `docker compose logs -f worker` | Celery 워커 로그 확인 |
| `docker compose exec app alembic upgrade head` | DB 마이그레이션 적용 |
| `docker compose exec app alembic revision --autogenerate -m "메시지"` | 마이그레이션 파일 생성 |
| `pytest tests/ -v` | 단위 테스트 |
| `pytest tests/ -v -m integration` | 실제 외부 API를 호출하는 통합 테스트 |
| `black .` / `ruff check .` | 포맷 / 린트 |

### Frontend (`web/`)

| 명령어 | 설명 |
|---|---|
| `npm run dev` | 개발 서버 실행 (http://localhost:5173) |
| `npm run build` | 타입 체크 + 프로덕션 빌드 |
| `npm run preview` | 빌드 결과 미리보기 |
| `npm run lint` | oxlint 린트 |
| `npm run format` | Prettier 포맷 적용 |

## Git Hook

커밋 시 `.githooks/pre-commit`이 스테이징된 파일 위치에 따라 검사를 실행합니다.

- `server/*.py` → black 포맷 + ruff 린트
- `web/**` → lint-staged (oxlint + Prettier)

`web`에서 `npm install`을 하면 자동으로 활성화됩니다.
백엔드만 사용한다면 가상환경을 활성화한 뒤 아래 스크립트를 한 번 실행하세요. hook 설정과 Python 의존성 설치를 함께 진행합니다.

```powershell
sh server/scripts/setup.sh
```
