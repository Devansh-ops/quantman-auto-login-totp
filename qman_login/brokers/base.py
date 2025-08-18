from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

@dataclass
class BrokerResult:
    broker: str
    ok: bool
    error: str | None = None
    screenshot_error: str | None = None
    screenshot_success: str | None = None
    debug_shots: list[str] | None = None
    trace_path: str | None = None

class Broker(Protocol):
    name: str
    quantman_button_selector: str
    def run(self, browser, settings) -> BrokerResult: ...
