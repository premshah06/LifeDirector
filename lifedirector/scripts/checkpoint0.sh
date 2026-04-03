#!/usr/bin/env bash
# Checkpoint 0 — Environment Gate
# Run after `docker compose up -d` to verify all 7 conditions pass.

set -euo pipefail

PASS=0
FAIL=0
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

check() {
  local desc="$1"
  local cmd="$2"
  if eval "$cmd" &>/dev/null; then
    echo -e "${GREEN}[PASS]${NC} $desc"
    ((PASS++))
  else
    echo -e "${RED}[FAIL]${NC} $desc"
    ((FAIL++))
  fi
}

echo ""
echo -e "${YELLOW}╔══════════════════════════════════════╗${NC}"
echo -e "${YELLOW}║   LifeDirector — Checkpoint 0        ║${NC}"
echo -e "${YELLOW}╚══════════════════════════════════════╝${NC}"
echo ""

# 1. FastAPI /health
check "FastAPI /health returns 200" \
  "curl -sf http://localhost:8000/health | grep -q '\"status\"'"

# 2. Ollama model list
check "Ollama responds to /api/tags" \
  "curl -sf http://localhost:11434/api/tags | grep -q 'models'"

# 3. Whisper docs
check "Whisper ASR service is up" \
  "curl -sf http://localhost:9000/docs | grep -q 'swagger'"

# 4. Whisper transcription (requires test.wav in scripts/)
if [[ -f "$(dirname "$0")/test.wav" ]]; then
  check "Whisper transcribes test.wav" \
    "curl -sf -X POST http://localhost:9000/asr?task=transcribe \
      -F 'audio_file=@$(dirname "$0")/test.wav' | grep -q '.'"
else
  echo -e "${YELLOW}[SKIP]${NC} Whisper transcription — place a test.wav in scripts/ to enable"
fi

# 5. fal.ai key configured
check "FAL_KEY is set in .env" \
  "grep -q '^FAL_KEY=' .env && ! grep -q 'your_fal_api_key_here' .env"

# 6. React dev server
check "React app loads on localhost:5173" \
  "curl -sf http://localhost:5173 | grep -q 'LifeDirector'"

# 7. SQLite DB (via alembic check — backend container)
check "Alembic migrations current" \
  "docker compose exec -T backend alembic current 2>&1 | grep -vq 'ERROR'"

echo ""
echo -e "${YELLOW}────────────────────────────────────────${NC}"
echo -e "  Passed: ${GREEN}${PASS}${NC}   Failed: ${RED}${FAIL}${NC}"
echo -e "${YELLOW}────────────────────────────────────────${NC}"
echo ""

if [[ $FAIL -gt 0 ]]; then
  echo -e "${RED}CHECKPOINT 0 FAILED — fix failures before Phase 1${NC}"
  exit 1
else
  echo -e "${GREEN}CHECKPOINT 0 PASSED — proceed to Phase 1${NC}"
fi
