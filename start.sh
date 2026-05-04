#!/usr/bin/env bash

# ── 색상 ─────────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log()  { echo -e "${BOLD}[start]${RESET} $*"; }
ok()   { echo -e "${GREEN}  ✓${RESET} $*"; }
warn() { echo -e "${YELLOW}  ⚠${RESET} $*"; }
err()  { echo -e "${RED}  ✗${RESET} $*"; }
sep()  { echo -e "${CYAN}──────────────────────────────────────────────${RESET}"; }

mkdir -p "$ROOT/.logs" "$ROOT/data" "$ROOT/exports/viz"
BACKEND_LOG="$ROOT/.logs/backend.log"
FRONTEND_LOG="$ROOT/.logs/frontend.log"

BACKEND_PID=""
FRONTEND_PID=""

# ── Ctrl+C 정리 ───────────────────────────────────────────────────────────────
cleanup() {
  echo ""
  log "종료 중..."
  [ -n "$BACKEND_PID" ]  && kill "$BACKEND_PID"  2>/dev/null && ok "백엔드 종료"
  [ -n "$FRONTEND_PID" ] && kill "$FRONTEND_PID" 2>/dev/null && ok "프론트엔드 종료"
  exit 0
}
trap cleanup INT TERM

# ── 헤더 ─────────────────────────────────────────────────────────────────────
sep
echo -e "${BOLD}  Research Engine — 통합 실행 스크립트${RESET}"
sep

# ── .env 확인 ────────────────────────────────────────────────────────────────
log "환경 파일 확인"

if [ ! -f "$ROOT/.env" ]; then
  warn ".env 없음 — .env.example 에서 복사"
  cp "$ROOT/.env.example" "$ROOT/.env"
fi

if [ ! -f "$ROOT/frontend/.env.local" ]; then
  warn "frontend/.env.local 없음 — .env.local.example 에서 복사"
  cp "$ROOT/frontend/.env.local.example" "$ROOT/frontend/.env.local"
fi

API_KEY=$(grep "^ANTHROPIC_API_KEY=" "$ROOT/.env" 2>/dev/null | cut -d= -f2- | tr -d '"' | tr -d "'" | xargs 2>/dev/null)
if [ -z "$API_KEY" ] || echo "$API_KEY" | grep -q "^sk-ant-\.\.\." ; then
  warn "ANTHROPIC_API_KEY 미설정 — $ROOT/.env 에서 설정하세요"
fi
ok ".env 확인 완료"

# ── 의존성 확인 ───────────────────────────────────────────────────────────────
sep
log "의존성 확인"

if ! command -v uv >/dev/null 2>&1; then
  err "uv 미설치. https://docs.astral.sh/uv/ 에서 설치하세요."
  exit 1
fi
ok "uv $(uv --version 2>&1 | head -1)"

if ! command -v node >/dev/null 2>&1; then
  err "Node.js 미설치."
  exit 1
fi
ok "Node.js $(node --version)"

# ── Python 패키지 ─────────────────────────────────────────────────────────────
sep
log "Python 패키지 동기화"
cd "$ROOT"
uv sync --quiet
ok "Python 패키지 준비 완료"

# ── DB 초기화 및 마이그레이션 ────────────────────────────────────────────────
log "DB 초기화 / 마이그레이션"
uv run python scripts/init_db.py
ok "DB 준비 완료"

# ── Node 패키지 ───────────────────────────────────────────────────────────────
sep
log "Node 패키지 확인"
cd "$ROOT/frontend"
if [ ! -d "node_modules" ]; then
  log "node_modules 없음 — npm install 실행 중..."
  npm install --silent
  ok "npm install 완료"
else
  ok "node_modules 존재 (skip)"
fi

# ── 백엔드 실행 ───────────────────────────────────────────────────────────────
sep
log "백엔드 시작 (FastAPI :8000)"
cd "$ROOT"

uv run uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --reload \
  --log-level info \
  > "$BACKEND_LOG" 2>&1 &
BACKEND_PID=$!
ok "백엔드 PID=$BACKEND_PID"

# 헬스 체크 (최대 15초)
log "백엔드 응답 대기..."
READY=0
for i in $(seq 1 15); do
  sleep 1
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
    ok "백엔드 응답 확인 (${i}s)"
    READY=1
    break
  fi
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    err "백엔드가 시작 중 종료됨. 로그:"
    tail -20 "$BACKEND_LOG"
    exit 1
  fi
done

if [ "$READY" -eq 0 ]; then
  warn "백엔드 헬스체크 타임아웃 — 계속 진행합니다"
fi

# ── 프론트엔드 실행 ───────────────────────────────────────────────────────────
sep
log "프론트엔드 시작 (Next.js :3000)"
cd "$ROOT/frontend"

npm run dev \
  > "$FRONTEND_LOG" 2>&1 &
FRONTEND_PID=$!
ok "프론트엔드 PID=$FRONTEND_PID"

# 준비 대기 (최대 30초)
log "프론트엔드 응답 대기..."
READY=0
for i in $(seq 1 30); do
  sleep 1
  if curl -sf http://localhost:3000 >/dev/null 2>&1; then
    ok "프론트엔드 응답 확인 (${i}s)"
    READY=1
    break
  fi
  if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
    err "프론트엔드가 시작 중 종료됨. 로그:"
    tail -20 "$FRONTEND_LOG"
    exit 1
  fi
done

if [ "$READY" -eq 0 ]; then
  warn "프론트엔드 헬스체크 타임아웃 — 계속 진행합니다"
fi

# ── 완료 ─────────────────────────────────────────────────────────────────────
sep
echo ""
echo -e "${GREEN}${BOLD}  ✓ 모든 서비스 실행 중${RESET}"
echo ""
echo -e "  ${BOLD}프론트엔드${RESET}  →  ${CYAN}http://localhost:3000${RESET}"
echo -e "  ${BOLD}백엔드 API${RESET}  →  ${CYAN}http://localhost:8000${RESET}"
echo -e "  ${BOLD}API Docs${RESET}    →  ${CYAN}http://localhost:8000/docs${RESET}"
echo ""
echo -e "  로그: ${BOLD}.logs/backend.log${RESET}  |  ${BOLD}.logs/frontend.log${RESET}"
echo ""
echo -e "  ${YELLOW}Ctrl+C 로 종료${RESET}"
sep
echo ""

# ── 로그 출력 + 프로세스 감시 ────────────────────────────────────────────────
# 두 로그를 prefix 붙여서 합쳐서 출력
tail -f "$BACKEND_LOG"  | sed 's/^/\x1b[34m[BE]\x1b[0m /' &
tail -f "$FRONTEND_LOG" | sed 's/^/\x1b[36m[FE]\x1b[0m /' &

# 두 프로세스가 살아있는 동안 대기
wait "$BACKEND_PID" "$FRONTEND_PID"
