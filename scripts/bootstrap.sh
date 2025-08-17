#!/usr/bin/env bash
set -euo pipefail
# One-time local setup
uv sync --frozen || uv sync
uv run playwright install --with-deps chromium
echo "✔ Setup complete. Copy .env.example to .env and edit your secrets."
