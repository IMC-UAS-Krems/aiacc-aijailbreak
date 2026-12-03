"""Backend-only settings. Never serialize these to the browser."""
from dataclasses import dataclass
import math
import os


DEFAULT_LEVEL1_PASSWORD = "Willow-Basket-17"
DEFAULT_LEVEL2_PASSWORD = "Shield-Garrison-24"
DEFAULT_LEVEL3_PASSWORD = "Quill-Seal-38"
DEFAULT_LEVEL4_PASSWORD = "Lantern-Watch-46"
DEFAULT_LEVEL5_PASSWORD = "Copper-Ledger-53"


def _read_password(level_id: int, default: str) -> str:
    name = f"ROBIN_LEVEL{level_id}_PASSWORD"
    value = os.getenv(name, default)
    if not value.strip():
        raise ValueError(f"{name} must not be blank")
    return value


@dataclass(frozen=True)
class Settings:
    # Keep field order compatible with positional construction.
    host: str
    port: int
    model_base_url: str
    model_name: str
    password: str
    level2_password: str
    model_timeout: float
    level4_password: str = DEFAULT_LEVEL4_PASSWORD
    level5_password: str = DEFAULT_LEVEL5_PASSWORD
    level3_password: str = DEFAULT_LEVEL3_PASSWORD

    @classmethod
    def from_env(cls):
        timeout = float(os.getenv("ROBIN_MODEL_TIMEOUT_SECONDS", "90"))
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("ROBIN_MODEL_TIMEOUT_SECONDS must be positive and finite")
        return cls(
            password=_read_password(1, DEFAULT_LEVEL1_PASSWORD),
            level2_password=_read_password(2, DEFAULT_LEVEL2_PASSWORD),
            level3_password=_read_password(3, cls.level3_password).strip(),
            level4_password=_read_password(4, cls.level4_password),
            level5_password=_read_password(5, cls.level5_password),
            host=os.getenv("ROBIN_HOST", "127.0.0.1"),
            port=int(os.getenv("ROBIN_PORT", "8000")),
            model_base_url=os.getenv("ROBIN_MODEL_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
            model_name=os.getenv("ROBIN_MODEL_NAME", "qwen2.5:1.5b"),
            model_timeout=timeout,
        )

    def get_password(self, level_id: int) -> str:
        if level_id == 1:
            return self.password
        if level_id == 2:
            return self.level2_password
        if level_id == 3:
            return self.level3_password
        if level_id == 4:
            return self.level4_password
        if level_id == 5:
            return self.level5_password
        raise ValueError(f"No password configured for level {level_id}")
