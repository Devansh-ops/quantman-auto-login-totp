from __future__ import annotations
from pathlib import Path
import json, time
from typing import Any

ARTIFACTS = Path("artifacts")
ARTIFACTS.mkdir(parents=True, exist_ok=True)

def write_json(name: str, data: Any) -> None:
    (ARTIFACTS / name).write_text(json.dumps(data, indent=2))

def stamp() -> str:
    return time.strftime("%Y%m%d-%H%M%S")

def safe_screenshot(page, name_prefix: str) -> str | None:
    try:
        p = ARTIFACTS / f"{name_prefix}-{stamp()}.png"
        page.screenshot(path=str(p), full_page=True)
        return str(p)
    except Exception:
        return None
