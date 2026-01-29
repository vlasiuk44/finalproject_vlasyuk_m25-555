from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from valutatrade_hub.infra.settings import SettingsLoader


class DatabaseManager:
    _instance: "DatabaseManager | None" = None

    def __new__(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._settings = SettingsLoader()
        return cls._instance

    def _read_json(self, path: str, default: Any) -> Any:
        file_path = Path(path)
        if not file_path.exists():
            return default
        try:
            return json.loads(file_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return default

    def _write_json(self, path: str, data: Any) -> None:
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = file_path.with_suffix(file_path.suffix + ".tmp")
        tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_path.replace(file_path)

    def read_users(self) -> list[dict[str, Any]]:
        return self._read_json(self._settings.get("USERS_FILE"), default=[])

    def write_users(self, users: list[dict[str, Any]]) -> None:
        self._write_json(self._settings.get("USERS_FILE"), users)

    def read_portfolios(self) -> list[dict[str, Any]]:
        return self._read_json(self._settings.get("PORTFOLIOS_FILE"), default=[])

    def write_portfolios(self, portfolios: list[dict[str, Any]]) -> None:
        self._write_json(self._settings.get("PORTFOLIOS_FILE"), portfolios)

    def read_rates(self) -> dict[str, Any]:
        return self._read_json(self._settings.get("RATES_FILE"), default={"pairs": {}, "last_refresh": None})

    def write_rates(self, rates: dict[str, Any]) -> None:
        self._write_json(self._settings.get("RATES_FILE"), rates)

    def read_history(self) -> list[dict[str, Any]]:
        return self._read_json(self._settings.get("HISTORY_FILE"), default=[])

    def write_history(self, history: list[dict[str, Any]]) -> None:
        self._write_json(self._settings.get("HISTORY_FILE"), history)
