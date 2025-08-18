from __future__ import annotations
from pathlib import Path
import json, time
from typing import Any
import re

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

def _slug(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9\-_.]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s or "step"

class StepShooter:
    def __init__(self, broker_name: str, enabled: bool):
        self.enabled = enabled
        self.i = 0
        self.prefix = broker_name.lower()

    def shot(self, page, label: str) -> str | None:
        if not self.enabled:
            return None
        self.i += 1
        fname = f"{self.prefix}-{self.i:02d}-{_slug(label)}-{stamp()}.png"
        path = ARTIFACTS / fname
        try:
            page.screenshot(path=str(path), full_page=True)
            return str(path)
        except Exception:
            return None
