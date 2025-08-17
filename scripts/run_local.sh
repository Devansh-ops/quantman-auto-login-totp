#!/usr/bin/env bash
set -euo pipefail
export PYTHONUNBUFFERED=1
uv run -m qman_login.cli
