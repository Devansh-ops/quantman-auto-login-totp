from __future__ import annotations
import os
from dataclasses import dataclass
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

# NEW: load .env into real environment so os.getenv works for generic/per-broker keys
from dotenv import load_dotenv
load_dotenv(dotenv_path=".env", override=False)

_TRUE = {"1", "true", "yes", "on", "y", "t"}

def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in _TRUE

@dataclass
class BrokerCreds:
    USER: str | None
    PASSWORD: str | None
    PIN: str | None
    TOTP_SECRET: str | None
    TOTP_ENABLED: bool

class Settings(BaseSettings):
    # leave extra="allow" or "ignore" — we now read undeclared keys via os.getenv
    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="allow")

    QUANTMAN_SIGN_IN_URL: str
    HEADLESS: bool = Field(default=True)
    BROKERS: str = Field(default="FLATTRADE", description="Comma-separated or JSON list")
    SCREENSHOT_ON_SUCCESS: bool = Field(default=False, description="Capture screenshot after successful login")
    DEBUG_SHOTS: bool = Field(default=False, description="Take a screenshot at each step")
    TRACE: bool = Field(default=False, description="Enable Playwright tracing (screenshot+snapshots)")
    # NEW: post-success settling
    SUCCESS_SETTLE_MS: int = Field(default=2000, description="Delay after success before screenshot")
    SUCCESS_READY_SELECTOR: str | None = Field(default=None, description="Optional selector to wait for on Quantman page")
    SUCCESS_READY_TIMEOUT_MS: int = Field(default=10000, description="Timeout when waiting for SUCCESS_READY_SELECTOR")

    def normalized_brokers(self) -> list[str]:
        raw = self.BROKERS
        if isinstance(raw, str) and raw.strip().startswith("["):
            import json
            try:
                arr = json.loads(raw)
                return [str(v).strip().upper() for v in arr if str(v).strip()]
            except Exception:
                pass
        return [v.strip().upper() for v in str(raw).split(",") if v.strip()]

    def _read(self, key: str) -> str | None:
        v = getattr(self, key, None)
        if v is not None:
            return str(v)
        return os.getenv(key)

    def get_creds(self, broker_name: str) -> BrokerCreds:
        b = broker_name.upper()
        only_one = len(self.normalized_brokers()) == 1

        user = self._read(f"{b}_USER")
        pwd = self._read(f"{b}_PASSWORD")
        pin = self._read(f"{b}_PIN")
        totp_secret = self._read(f"{b}_TOTP_SECRET")
        totp_enabled_env = self._read(f"{b}_TOTP_ENABLED")

        if only_one:
            user = user or self._read("USER")
            pwd = pwd or self._read("PASSWORD")
            pin = pin or self._read("PIN")
            totp_secret = totp_secret or self._read("TOTP_SECRET")
            totp_enabled_env = totp_enabled_env or self._read("TOTP_ENABLED")

        totp_enabled = _parse_bool(totp_enabled_env, default=bool(totp_secret))

        return BrokerCreds(
            USER=user,
            PASSWORD=pwd,
            PIN=pin,
            TOTP_SECRET=totp_secret,
            TOTP_ENABLED=totp_enabled,
        )
