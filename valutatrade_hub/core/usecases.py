from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from valutatrade_hub.core.currencies import get_currency
from valutatrade_hub.core.exceptions import ApiRequestError
from valutatrade_hub.core.models import Portfolio, User, Wallet
from valutatrade_hub.core.utils import is_fresh, normalize_currency_code, validate_amount
from valutatrade_hub.decorators import log_action as log_action_global
from valutatrade_hub.infra.database import DatabaseManager
from valutatrade_hub.infra.settings import SettingsLoader


@dataclass
class Session:
    user_id: int | None = None
    username: str | None = None


_SESSION = Session()


def _get_db() -> DatabaseManager:
    return DatabaseManager()


def _get_settings() -> SettingsLoader:
    return SettingsLoader()


def _load_portfolio(user_id: int) -> Portfolio:
    db = _get_db()
    portfolios = db.read_portfolios()
    user = _load_user(user_id)
    for entry in portfolios:
        if entry["user_id"] == user_id:
            portfolio = Portfolio.from_dict(entry)
            portfolio._user = user
            return portfolio
    return Portfolio(user_id=user_id, user=user)


def _save_portfolio(portfolio: Portfolio) -> None:
    db = _get_db()
    portfolios = db.read_portfolios()
    updated = False
    for idx, entry in enumerate(portfolios):
        if entry["user_id"] == portfolio.user_id:
            portfolios[idx] = portfolio.to_dict()
            updated = True
            break
    if not updated:
        portfolios.append(portfolio.to_dict())
    db.write_portfolios(portfolios)


def _load_user(user_id: int) -> User:
    db = _get_db()
    users = db.read_users()
    for entry in users:
        if entry["user_id"] == user_id:
            return User.from_dict(entry)
    raise ValueError(f"Пользователь с id={user_id} не найден")


def _get_stub_rates() -> dict[str, dict[str, Any]]:
    now = datetime.utcnow().isoformat(timespec="seconds")
    return {
        "pairs": {
            "EUR_USD": {"rate": 1.0786, "updated_at": now, "source": "StubRates"},
            "BTC_USD": {"rate": 59337.21, "updated_at": now, "source": "StubRates"},
            "RUB_USD": {"rate": 0.01016, "updated_at": now, "source": "StubRates"},
            "ETH_USD": {"rate": 3720.00, "updated_at": now, "source": "StubRates"},
            "GBP_USD": {"rate": 1.25, "updated_at": now, "source": "StubRates"},
            "SOL_USD": {"rate": 145.12, "updated_at": now, "source": "StubRates"},
        },
        "last_refresh": now,
    }


def _ensure_rate(code_from: str, code_to: str) -> dict[str, Any]:
    db = _get_db()
    settings = _get_settings()
    rates = db.read_rates()
    pair_key = f"{code_from}_{code_to}"
    pair = rates.get("pairs", {}).get(pair_key)

    if pair and is_fresh(pair.get("updated_at", ""), settings.get("RATES_TTL_SECONDS")):
        return pair

    stub_rates = _get_stub_rates()
    db.write_rates(stub_rates)
    refreshed_pair = stub_rates.get("pairs", {}).get(pair_key)
    if refreshed_pair is None:
        raise ApiRequestError(f"Курс {code_from}→{code_to} недоступен.")
    return refreshed_pair


@log_action_global(action="REGISTER")
def register_user(username: str, password: str) -> User:
    if not username:
        raise ValueError("Имя не может быть пустым.")
    if not password or len(password) < 4:
        raise ValueError("Пароль должен быть не короче 4 символов")

    db = _get_db()
    users = db.read_users()
    if any(user["username"] == username for user in users):
        raise ValueError(f"Имя пользователя '{username}' уже занято")

    user_id = max((user["user_id"] for user in users), default=0) + 1
    user = User.create(user_id=user_id, username=username, password=password)
    users.append(user.to_dict())
    db.write_users(users)

    portfolio = Portfolio(user_id=user_id, user=user)
    _save_portfolio(portfolio)
    return user


@log_action_global(action="LOGIN")
def login_user(username: str, password: str) -> User:
    db = _get_db()
    users = db.read_users()
    for entry in users:
        if entry["username"] == username:
            user = User.from_dict(entry)
            if user.verify_password(password):
                _SESSION.user_id = user.user_id
                _SESSION.username = user.username
                return user
            raise ValueError("Неверный пароль")
    raise ValueError(f"Пользователь '{username}' не найден")


def get_current_user() -> Session:
    return _SESSION


def show_portfolio(base_currency: str = "USD") -> tuple[Portfolio, dict[str, Any], float]:
    if _SESSION.user_id is None:
        raise PermissionError("Сначала выполните login")
    base = normalize_currency_code(base_currency)
    get_currency(base)

    portfolio = _load_portfolio(_SESSION.user_id)
    rates = _get_db().read_rates()
    exchange_rates = {k: v.get("rate") for k, v in rates.get("pairs", {}).items()}
    total = portfolio.get_total_value(exchange_rates, base)
    return portfolio, rates, total


@log_action_global(action="BUY", verbose=True)
def buy(user_id: int, currency_code: str, amount: float, base: str = "USD") -> dict[str, Any]:
    if _SESSION.user_id != user_id:
        raise PermissionError("Сначала выполните login")
    amount_value = validate_amount(amount)
    currency = get_currency(currency_code)
    base_code = normalize_currency_code(base)
    get_currency(base_code)

    portfolio = _load_portfolio(user_id)
    wallet = portfolio.get_wallet(currency.code)
    if wallet is None:
        wallet = portfolio.add_currency(currency.code)

    rate_info = _ensure_rate(currency.code, base_code)
    usd_wallet = portfolio.get_wallet(base_code)
    if usd_wallet is None:
        usd_wallet = portfolio.add_currency(base_code)

    cost = amount_value * rate_info["rate"]
    usd_wallet.withdraw(cost)

    before = wallet.balance
    wallet.deposit(amount_value)
    after = wallet.balance

    _save_portfolio(portfolio)

    return {
        "currency": currency.code,
        "amount": amount_value,
        "before": before,
        "after": after,
        "rate": rate_info["rate"],
        "base": base_code,
        "estimated_cost": cost,
    }


@log_action_global(action="SELL", verbose=True)
def sell(user_id: int, currency_code: str, amount: float, base: str = "USD") -> dict[str, Any]:
    if _SESSION.user_id != user_id:
        raise PermissionError("Сначала выполните login")
    amount_value = validate_amount(amount)
    currency = get_currency(currency_code)
    base_code = normalize_currency_code(base)
    get_currency(base_code)

    portfolio = _load_portfolio(user_id)
    wallet = portfolio.get_wallet(currency.code)
    if wallet is None:
        raise ValueError(f"У вас нет кошелька '{currency.code}'. Добавьте валюту: она создаётся автоматически при первой покупке.")

    rate_info = _ensure_rate(currency.code, base_code)
    usd_wallet = portfolio.get_wallet(base_code)
    if usd_wallet is None:
        usd_wallet = portfolio.add_currency(base_code)

    before = wallet.balance
    wallet.withdraw(amount_value)
    after = wallet.balance

    revenue = amount_value * rate_info["rate"]
    usd_wallet.deposit(revenue)

    _save_portfolio(portfolio)

    return {
        "currency": currency.code,
        "amount": amount_value,
        "before": before,
        "after": after,
        "rate": rate_info["rate"],
        "base": base_code,
        "estimated_return": revenue,
    }


def get_rate(from_code: str, to_code: str) -> dict[str, Any]:
    from_currency = get_currency(from_code)
    to_currency = get_currency(to_code)
    try:
        pair = _ensure_rate(from_currency.code, to_currency.code)
    except ApiRequestError:
        reverse_pair = _ensure_rate(to_currency.code, from_currency.code)
        pair = {
            "rate": 1 / reverse_pair["rate"],
            "updated_at": reverse_pair["updated_at"],
            "source": reverse_pair.get("source"),
        }
    return {
        "pair": f"{from_currency.code}_{to_currency.code}",
        "rate": pair["rate"],
        "updated_at": pair["updated_at"],
        "reverse_rate": 1 / pair["rate"] if pair["rate"] else None,
    }
