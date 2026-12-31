#!/usr/bin/env bash
# Arranca llama-server para el lote y lo cierra al terminar. Uso: score-llm.sh /ruta/modelo.gguf
set -euo pipefail
llama-server -m "$1" --host 127.0.0.1 --port 8080 -c 4096 &
server=$!
trap 'kill $server' EXIT
until curl -sf http://127.0.0.1:8080/health >/dev/null; do kill -0 $server; sleep 2; done
uv run senti score --scorer llm
