#!/usr/bin/env bash
# Pull required Ollama models after `docker compose up ollama`
# Run once after first launch.

set -euo pipefail

OLLAMA_URL="${OLLAMA_HOST:-http://localhost:11434}"
MODEL="${OLLAMA_NARRATIVE_MODEL:-llama3.2}"

echo "Pulling Ollama model: $MODEL"
curl -sf "${OLLAMA_URL}/api/pull" \
  -d "{\"name\": \"${MODEL}\"}" \
  --no-buffer | while IFS= read -r line; do
    status=$(echo "$line" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('status',''))" 2>/dev/null || echo "")
    [[ -n "$status" ]] && echo "  $status"
  done

echo "Done. Verify with: curl ${OLLAMA_URL}/api/tags"
