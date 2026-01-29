from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from valutatrade_hub.core.exceptions import ApiRequestError
from valutatrade_hub.parser_service.api_clients import CoinGeckoClient, ExchangeRateApiClient
from valutatrade_hub.parser_service.config import ParserConfig
from valutatrade_hub.parser_service.storage import RatesStorage


class RatesUpdater:
    def __init__(self, storage: RatesStorage, config: ParserConfig | None = None) -> None:
        self._config = config or ParserConfig()
        self._storage = storage
        self._logger = logging.getLogger("valutatrade_hub.parser_service")

    def run_update(self, source: str | None = None) -> dict[str, Any]:
        self._logger.info("Starting rates update...")
        clients = self._build_clients(source)
        combined: dict[str, dict[str, Any]] = {}
        errors: list[str] = []

        for name, client in clients.items():
            try:
                self._logger.info("Fetching from %s...", name)
                rates = client.fetch_rates()
                combined.update(rates)
                self._logger.info("Fetching from %s... OK (%d rates)", name, len(rates))
            except ApiRequestError as exc:
                self._logger.error("Failed to fetch from %s: %s", name, exc)
                errors.append(str(exc))

        last_refresh = datetime.now(timezone.utc).isoformat(timespec="seconds")
        updated = self._merge_and_store(combined, last_refresh)
        self._write_history(combined)

        return {"total": updated, "last_refresh": last_refresh, "errors": errors}

    def _build_clients(self, source: str | None) -> dict[str, Any]:
        clients: dict[str, Any] = {}
        if source in (None, "coingecko"):
            clients["CoinGecko"] = CoinGeckoClient(self._config)
        if source in (None, "exchangerate"):
            clients["ExchangeRate-API"] = ExchangeRateApiClient(self._config)
        return clients

    def _merge_and_store(self, new_rates: dict[str, dict[str, Any]], last_refresh: str) -> int:
        rates_data = self._storage.read_rates()
        pairs = rates_data.get("pairs", {})
        updated_count = 0

        for pair, info in new_rates.items():
            existing = pairs.get(pair)
            if not existing:
                pairs[pair] = info
                updated_count += 1
                continue
            if _is_newer(info.get("updated_at"), existing.get("updated_at")):
                pairs[pair] = info
                updated_count += 1

        rates_data["pairs"] = pairs
        rates_data["last_refresh"] = last_refresh
        self._storage.write_rates(rates_data)
        return updated_count

    def _write_history(self, new_rates: dict[str, dict[str, Any]]) -> None:
        entries = []
        for pair, info in new_rates.items():
            from_code, to_code = pair.split("_", 1)
            timestamp = info.get("updated_at")
            entry_id = self._storage.build_entry_id(from_code, to_code, timestamp)
            entries.append(
                {
                    "id": entry_id,
                    "from_currency": from_code,
                    "to_currency": to_code,
                    "rate": info["rate"],
                    "timestamp": timestamp,
                    "source": info.get("source"),
                    "meta": info.get("meta", {}),
                }
            )
        if entries:
            self._storage.append_history(entries)


def _is_newer(new_ts: str | None, old_ts: str | None) -> bool:
    if not new_ts:
        return False
    if not old_ts:
        return True
    try:
        return _parse_iso(new_ts) > _parse_iso(old_ts)
    except ValueError:
        return False


def _parse_iso(value: str) -> datetime:
    if value.endswith("Z"):
        value = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed
