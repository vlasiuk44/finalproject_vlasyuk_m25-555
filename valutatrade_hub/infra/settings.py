from __future__ import annotations

from pathlib import Path
import tomllib
from typing import Any


class SettingsLoader:
    _instance: "SettingsLoader | None" = None

    def __new__(cls) -> "SettingsLoader":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_defaults()
        return cls._instance

    def _load_defaults(self) -> None:
        root = Path(__file__).resolve().parents[2]
        data_dir = root / "data"
        settings: dict[str, Any] = {
            "DATA_DIR": str(data_dir),
            "USERS_FILE": str(data_dir / "users.json"),
            "PORTFOLIOS_FILE": str(data_dir / "portfolios.json"),
            "RATES_FILE": str(data_dir / "rates.json"),
            "HISTORY_FILE": str(data_dir / "exchange_rates.json"),
            "RATES_TTL_SECONDS": 300,
            "DEFAULT_BASE_CURRENCY": "USD",
            "LOG_DIR": str(root / "logs"),
            "LOG_LEVEL": "INFO",
            "LOG_MAX_BYTES": 1_000_000,
            "LOG_BACKUP_COUNT": 3,
        }
        settings.update(self._load_from_pyproject(root))
        data_dir_path = Path(settings["DATA_DIR"])
        settings["USERS_FILE"] = str(data_dir_path / "users.json")
        settings["PORTFOLIOS_FILE"] = str(data_dir_path / "portfolios.json")
        settings["RATES_FILE"] = str(data_dir_path / "rates.json")
        settings["HISTORY_FILE"] = str(data_dir_path / "exchange_rates.json")
        settings["LOG_DIR"] = str(Path(settings["LOG_DIR"]))
        self._settings = settings

    def _load_from_pyproject(self, root: Path) -> dict[str, Any]:
        pyproject_path = root / "pyproject.toml"
        if not pyproject_path.exists():
            return {}
        try:
            data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            return {}
        tool_section = data.get("tool", {})
        vt = tool_section.get("valutatrade", {})
        if not isinstance(vt, dict):
            return {}
        return {
            "DATA_DIR": vt.get("data_dir", str(root / "data")),
            "RATES_TTL_SECONDS": vt.get("rates_ttl_seconds", 300),
            "DEFAULT_BASE_CURRENCY": vt.get("default_base_currency", "USD"),
            "LOG_DIR": vt.get("log_dir", str(root / "logs")),
            "LOG_LEVEL": vt.get("log_level", "INFO"),
            "LOG_MAX_BYTES": vt.get("log_max_bytes", 1_000_000),
            "LOG_BACKUP_COUNT": vt.get("log_backup_count", 3),
        }

    def get(self, key: str, default: Any | None = None) -> Any:
        return self._settings.get(key, default)

    def reload(self) -> None:
        self._load_defaults()
