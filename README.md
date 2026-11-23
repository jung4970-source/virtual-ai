# Virtual AI

로컬 LLM과 장기 기억, 음성 응답, Live2D 캐릭터를 연결하는 개인 개발 프로젝트입니다.

- **백엔드** — Python과 FastAPI에서 Ollama의 Qwen3:8B를 호출하고 대화 및 관리자 API를 제공합니다.
- **데이터** — PostgreSQL에서 대화 이력과 장기 기억을 관리합니다. 기억 검색과 변경 승인 기능을 구현했고, 비동기 기억 처리용 워커와 마이그레이션은 검증 단계입니다.
- **웹** — React와 TypeScript로 사용자 채팅과 관리자 화면을 구성합니다.
- **음성과 캐릭터** — STT/TTS 모듈과 WebAudio 기반 Live2D 립싱크 연동 코드를 포함합니다.

## 소스 구조

| 경로 | 내용 |
| --- | --- |
| `backend/` | FastAPI, 모델 연동, 기억 관리, 음성 처리 |
| `frontend/` | React 채팅 및 관리자 화면 |
| `database/migrations/` | 기존 DB에 적용하는 V2 기억 처리 마이그레이션 |
| `deployment/web/` | Nginx 웹 이미지 및 로컬 Compose 설정 |
| `live2d/` | 음성 메시지 수신과 립싱크 파라미터 처리 코드 |

## 개발 환경

프런트엔드는 Node.js 22 환경에서 의존성을 설치하고 빌드할 수 있습니다.

```sh
cd frontend
npm ci
npm run build
```

백엔드 이미지는 저장소 루트에서 빌드합니다.

```sh
docker build -t virtual-ai-backend ./backend
```

통합 실행에는 PostgreSQL 및 프로젝트 스키마, Ollama 모델, 음성 서비스와 환경 변수가 필요합니다. `compose.v2.yaml`은 별도 환경에서 백엔드와 기억 워커를 검증할 때 사용합니다. Live2D 화면을 통합하려면 Cubism SDK와 사용 권한이 있는 모델을 별도로 준비해야 합니다.
