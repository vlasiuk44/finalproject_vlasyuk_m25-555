from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from valutatrade_hub.parser_service.config import ParserConfig


class RatesStorage:
    def __init__(self, config: ParserConfig | None = None) -> None:
        self._config = config or ParserConfig()

    def read_rates(self) -> dict[str, Any]:
        path = Path(self._config.RATES_FILE_PATH)
        if not path.exists():
            return {"pairs": {}, "last_refresh": None}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {"pairs": {}, "last_refresh": None}

    def write_rates(self, data: dict[str, Any]) -> None:
        path = Path(self._config.RATES_FILE_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    def read_history(self) -> list[dict[str, Any]]:
        path = Path(self._config.HISTORY_FILE_PATH)
        if not path.exists():
            return []
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    def append_history(self, entries: list[dict[str, Any]]) -> None:
        history = self.read_history()
        existing_ids = {item.get("id") for item in history}
        for entry in entries:
            if entry["id"] in existing_ids:
                continue
            history.append(entry)
        path = Path(self._config.HISTORY_FILE_PATH)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    @staticmethod
    def build_entry_id(from_code: str, to_code: str, timestamp: str) -> str:
        return f"{from_code}_{to_code}_{timestamp}"
