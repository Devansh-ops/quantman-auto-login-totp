from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol

@dataclass
class BrokerResult:
    broker: str
    ok: bool
    error: str | None = None
    screenshot: str | None = None

class Broker(Protocol):
    name: str
    quantman_button_selector: str
    def run(self, browser, settings) -> BrokerResult: ...
