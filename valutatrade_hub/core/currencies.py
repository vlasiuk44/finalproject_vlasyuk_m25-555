from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from valutatrade_hub.core.exceptions import CurrencyNotFoundError
from valutatrade_hub.core.utils import normalize_currency_code


@dataclass(frozen=True)
class Currency(ABC):
    name: str
    code: str

    def __post_init__(self) -> None:
        normalized = normalize_currency_code(self.code)
        if not self.name:
            raise ValueError("Currency name cannot be empty.")
        object.__setattr__(self, "code", normalized)

    @abstractmethod
    def get_display_info(self) -> str:
        raise NotImplementedError


@dataclass(frozen=True)
class FiatCurrency(Currency):
    issuing_country: str

    def get_display_info(self) -> str:
        return f"[FIAT] {self.code} — {self.name} (Issuing: {self.issuing_country})"


@dataclass(frozen=True)
class CryptoCurrency(Currency):
    algorithm: str
    market_cap: float

    def get_display_info(self) -> str:
        return f"[CRYPTO] {self.code} — {self.name} (Algo: {self.algorithm}, MCAP: {self.market_cap:.2e})"


_CURRENCY_REGISTRY: dict[str, Currency] = {
    "USD": FiatCurrency(name="US Dollar", code="USD", issuing_country="United States"),
    "EUR": FiatCurrency(name="Euro", code="EUR", issuing_country="Eurozone"),
    "GBP": FiatCurrency(name="British Pound", code="GBP", issuing_country="United Kingdom"),
    "RUB": FiatCurrency(name="Russian Ruble", code="RUB", issuing_country="Russia"),
    "BTC": CryptoCurrency(name="Bitcoin", code="BTC", algorithm="SHA-256", market_cap=1.12e12),
    "ETH": CryptoCurrency(name="Ethereum", code="ETH", algorithm="Ethash", market_cap=4.5e11),
    "SOL": CryptoCurrency(name="Solana", code="SOL", algorithm="Proof of History", market_cap=7.8e10),
}


def get_currency(code: str) -> Currency:
    normalized = normalize_currency_code(code)
    currency = _CURRENCY_REGISTRY.get(normalized)
    if currency is None:
        raise CurrencyNotFoundError(normalized)
    return currency
