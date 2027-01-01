"""Environment-backed application settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _truthy(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8765
    ledger_path: Path = Path.home() / ".axersa" / "ledger.sqlite3"
    demo_enabled: bool = False
    webhook_secret: str | None = None
    ambient_llm_api_key: str | None = None
    ambient_llm_model: str = "gpt-6.3-astra"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            host=os.getenv("AXERSA_HOST", "127.0.0.1"),
            port=int(os.getenv("AXERSA_PORT", "8765")),
            ledger_path=Path(
                os.path.expandvars(os.path.expanduser(
                    os.getenv("AXERSA_LEDGER_PATH", "~/.axersa/ledger.sqlite3")
                ))
            ),
            demo_enabled=_truthy(os.getenv("AXERSA_DEMO_ENABLED"), default=False),
            webhook_secret=os.getenv("AXERSA_WEBHOOK_SECRET") or None,
            ambient_llm_api_key=os.getenv("AXERSA_OPENAI_API_KEY") or None,
            ambient_llm_model=os.getenv("AXERSA_AMBIENT_MODEL", "gpt-6.3-astra"),
        )
