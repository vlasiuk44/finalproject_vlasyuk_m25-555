from __future__ import annotations

import abc
from datetime import datetime, timezone
from typing import Any

import requests
import time

from valutatrade_hub.core.exceptions import ApiRequestError
from valutatrade_hub.parser_service.config import ParserConfig


class BaseApiClient(abc.ABC):
    @abc.abstractmethod
    def fetch_rates(self) -> dict[str, dict[str, Any]]:
        raise NotImplementedError


class CoinGeckoClient(BaseApiClient):
    def __init__(self, config: ParserConfig) -> None:
        self._config = config

    def fetch_rates(self) -> dict[str, dict[str, Any]]:
        ids = ",".join(self._config.CRYPTO_ID_MAP.values())
        params = {"ids": ids, "vs_currencies": self._config.BASE_CURRENCY.lower()}
        start = time.perf_counter()
        try:
            response = requests.get(
                self._config.COINGECKO_URL,
                params=params,
                timeout=self._config.REQUEST_TIMEOUT,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as exc:  # noqa: BLE001
            raise ApiRequestError(str(exc)) from exc
        request_ms = int((time.perf_counter() - start) * 1000)

        data = response.json()
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rates: dict[str, dict[str, Any]] = {}
        for code, coin_id in self._config.CRYPTO_ID_MAP.items():
            price = data.get(coin_id, {}).get(self._config.BASE_CURRENCY.lower())
            if price is None:
                continue
            rates[f"{code}_{self._config.BASE_CURRENCY}"] = {
                "rate": float(price),
                "updated_at": timestamp,
                "source": "CoinGecko",
                "meta": {
                    "raw_id": coin_id,
                    "request_ms": request_ms,
                    "status_code": response.status_code,
                    "etag": response.headers.get("ETag"),
                },
            }
        return rates


class ExchangeRateApiClient(BaseApiClient):
    def __init__(self, config: ParserConfig) -> None:
        self._config = config

    def fetch_rates(self) -> dict[str, dict[str, Any]]:
        if not self._config.EXCHANGERATE_API_KEY:
            raise ApiRequestError("EXCHANGERATE_API_KEY is not set.")

        url = f"{self._config.EXCHANGERATE_API_URL}/{self._config.EXCHANGERATE_API_KEY}/latest/{self._config.BASE_CURRENCY}"
        start = time.perf_counter()
        try:
            response = requests.get(url, timeout=self._config.REQUEST_TIMEOUT)
            response.raise_for_status()
        except requests.exceptions.RequestException as exc:  # noqa: BLE001
            raise ApiRequestError(str(exc)) from exc
        request_ms = int((time.perf_counter() - start) * 1000)

        data = response.json()
        if data.get("result") != "success":
            raise ApiRequestError(data.get("error-type", "Unknown API error"))

        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rates: dict[str, dict[str, Any]] = {}
        for code in self._config.FIAT_CURRENCIES:
            price = data.get("rates", {}).get(code)
            if price is None:
                continue
            rates[f"{code}_{self._config.BASE_CURRENCY}"] = {
                "rate": float(price),
                "updated_at": timestamp,
                "source": "ExchangeRate-API",
                "meta": {
                    "raw_id": code,
                    "request_ms": request_ms,
                    "status_code": response.status_code,
                    "etag": response.headers.get("ETag"),
                },
            }
        return rates
