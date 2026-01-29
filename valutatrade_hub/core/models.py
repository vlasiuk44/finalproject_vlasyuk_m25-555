from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from valutatrade_hub.core.exceptions import InsufficientFundsError
from valutatrade_hub.core.utils import normalize_currency_code


def _hash_password(password: str, salt: str) -> str:
    return hashlib.sha256(f"{password}{salt}".encode("utf-8")).hexdigest()


@dataclass
class User:
    _user_id: int
    _username: str
    _hashed_password: str
    _salt: str
    _registration_date: datetime

    def __init__(
        self,
        user_id: int,
        username: str,
        hashed_password: str,
        salt: str,
        registration_date: datetime,
    ) -> None:
        self.user_id = user_id
        self.username = username
        self._hashed_password = hashed_password
        self._salt = salt
        self._registration_date = registration_date

    @property
    def user_id(self) -> int:
        return self._user_id

    @user_id.setter
    def user_id(self, value: int) -> None:
        if not isinstance(value, int) or value <= 0:
            raise ValueError("user_id must be positive int")
        self._user_id = value

    @property
    def username(self) -> str:
        return self._username

    @username.setter
    def username(self, value: str) -> None:
        if not value:
            raise ValueError("Имя не может быть пустым.")
        self._username = value

    @property
    def hashed_password(self) -> str:
        return self._hashed_password

    @property
    def salt(self) -> str:
        return self._salt

    @property
    def registration_date(self) -> datetime:
        return self._registration_date

    def get_user_info(self) -> dict[str, Any]:
        return {
            "user_id": self._user_id,
            "username": self._username,
            "registration_date": self._registration_date.isoformat(),
        }

    def change_password(self, new_password: str) -> None:
        if not new_password or len(new_password) < 4:
            raise ValueError("Пароль должен быть не короче 4 символов")
        new_salt = secrets.token_hex(4)
        self._salt = new_salt
        self._hashed_password = _hash_password(new_password, new_salt)

    def verify_password(self, password: str) -> bool:
        return _hash_password(password, self._salt) == self._hashed_password

    @classmethod
    def create(cls, user_id: int, username: str, password: str) -> "User":
        if not password or len(password) < 4:
            raise ValueError("Пароль должен быть не короче 4 символов")
        salt = secrets.token_hex(4)
        hashed_password = _hash_password(password, salt)
        return cls(user_id, username, hashed_password, salt, datetime.utcnow())

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_id": self._user_id,
            "username": self._username,
            "hashed_password": self._hashed_password,
            "salt": self._salt,
            "registration_date": self._registration_date.isoformat(),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "User":
        return cls(
            user_id=int(payload["user_id"]),
            username=str(payload["username"]),
            hashed_password=str(payload["hashed_password"]),
            salt=str(payload["salt"]),
            registration_date=datetime.fromisoformat(payload["registration_date"]),
        )


@dataclass
class Wallet:
    currency_code: str
    _balance: float = 0.0

    def __init__(self, currency_code: str, balance: float = 0.0) -> None:
        self.currency_code = normalize_currency_code(currency_code)
        self.balance = balance

    @property
    def balance(self) -> float:
        return self._balance

    @balance.setter
    def balance(self, value: float) -> None:
        try:
            value_float = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("Баланс должен быть числом") from exc
        if value_float < 0:
            raise ValueError("Баланс не может быть отрицательным")
        self._balance = value_float

    def deposit(self, amount: float) -> None:
        if amount <= 0:
            raise ValueError("'amount' должен быть положительным числом")
        self._balance += amount

    def withdraw(self, amount: float) -> None:
        if amount <= 0:
            raise ValueError("'amount' должен быть положительным числом")
        if amount > self._balance:
            raise InsufficientFundsError(self._balance, amount, self.currency_code)
        self._balance -= amount

    def get_balance_info(self) -> str:
        return f"{self.currency_code}: {self._balance:.4f}"

    def to_dict(self) -> dict[str, Any]:
        return {"currency_code": self.currency_code, "balance": self._balance}

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Wallet":
        return cls(currency_code=payload["currency_code"], balance=payload.get("balance", 0.0))


@dataclass
class Portfolio:
    _user_id: int
    _wallets: dict[str, Wallet]
    _user: User | None = None

    def __init__(
        self,
        user_id: int,
        wallets: dict[str, Wallet] | None = None,
        user: User | None = None,
    ) -> None:
        self._user_id = user_id
        self._wallets = wallets or {}
        self._user = user

    @property
    def user(self) -> User:
        if self._user is None:
            raise ValueError("User is not attached to portfolio")
        return self._user

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def wallets(self) -> dict[str, Wallet]:
        return dict(self._wallets)

    def add_currency(self, currency_code: str) -> Wallet:
        code = normalize_currency_code(currency_code)
        if code in self._wallets:
            raise ValueError(f"Кошелёк '{code}' уже существует")
        wallet = Wallet(code)
        self._wallets[code] = wallet
        return wallet

    def get_wallet(self, currency_code: str) -> Wallet | None:
        code = normalize_currency_code(currency_code)
        return self._wallets.get(code)

    def get_total_value(self, exchange_rates: dict[str, float], base_currency: str = "USD") -> float:
        base = normalize_currency_code(base_currency)
        total = 0.0
        for code, wallet in self._wallets.items():
            if code == base:
                total += wallet.balance
                continue
            rate_key = f"{code}_{base}"
            rate = exchange_rates.get(rate_key)
            if rate is None:
                continue
            total += wallet.balance * rate
        return total

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_id": self._user_id,
            "wallets": {code: wallet.to_dict() for code, wallet in self._wallets.items()},
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Portfolio":
        wallets = {
            code: Wallet(currency_code=code, balance=data.get("balance", 0.0))
            for code, data in payload.get("wallets", {}).items()
        }
        return cls(user_id=int(payload["user_id"]), wallets=wallets)
