#!/bin/bash
# Bootstrap memory volume on first deploy, then start the app.

MEMORY_PATH="${MEMORY_PATH:-/data/memory}"

if [ -z "$(ls -A "$MEMORY_PATH" 2>/dev/null)" ]; then
    echo "[entrypoint] Initializing memory from seed..."
    mkdir -p "$MEMORY_PATH"
    cp -r /app/memory-seed/. "$MEMORY_PATH/"
    echo "[entrypoint] Memory initialized."
fi

exec uvicorn main:app --host 0.0.0.0 --port 8080
