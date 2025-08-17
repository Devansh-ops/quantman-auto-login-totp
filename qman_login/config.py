from __future__ import annotations
import os
from dataclasses import dataclass
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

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
    model_config = SettingsConfigDict(env_file=".env", env_prefix="", extra="ignore")

    # Core
    QUANTMAN_SIGN_IN_URL: str
    HEADLESS: bool = Field(default=True, description="Run browser headless in CI")
    BROKERS: List[str] = Field(default_factory=lambda: ["FLATTRADE"])

    def normalized_brokers(self) -> list[str]:
        vals = self.BROKERS if isinstance(self.BROKERS, list) else str(self.BROKERS).split(",")
        return [v.strip().upper() for v in vals if v.strip()]

    def get_creds(self, broker_name: str) -> BrokerCreds:
        """
        Precedence:
        1) <BROKER>_USER / _PASSWORD / _PIN / _TOTP_SECRET / _TOTP_ENABLED
        2) If only ONE broker is selected, fall back to generic USER / PASSWORD / PIN / TOTP_*
        3) Default TOTP_ENABLED: True if a TOTP_SECRET is present, else False
        """
        b = broker_name.upper()
        only_one = len(self.normalized_brokers()) == 1

        def g(key: str) -> str | None:
            return os.getenv(key)

        # Per-broker overrides
        user = g(f"{b}_USER")
        pwd = g(f"{b}_PASSWORD")
        pin = g(f"{b}_PIN")
        totp_secret = g(f"{b}_TOTP_SECRET")
        totp_enabled_env = g(f"{b}_TOTP_ENABLED")

        # Generic fallbacks (only when running a single broker)
        if only_one:
            user = user or g("USER")
            pwd = pwd or g("PASSWORD")
            pin = pin or g("PIN")
            totp_secret = totp_secret or g("TOTP_SECRET")
            totp_enabled_env = totp_enabled_env or g("TOTP_ENABLED")

        # Auto-default TOTP_ENABLED based on presence of secret
        totp_enabled = _parse_bool(totp_enabled_env, default=bool(totp_secret))

        return BrokerCreds(
            USER=user,
            PASSWORD=pwd,
            PIN=pin,
            TOTP_SECRET=totp_secret,
            TOTP_ENABLED=totp_enabled,
        )
