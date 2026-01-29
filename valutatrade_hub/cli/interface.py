from __future__ import annotations

import argparse
import sys
import textwrap
from typing import Any

import shlex
from prettytable import PrettyTable

from valutatrade_hub.core.exceptions import ApiRequestError, CurrencyNotFoundError, InsufficientFundsError
from valutatrade_hub.core.usecases import (
    buy,
    get_current_user,
    get_rate,
    login_user,
    register_user,
    sell,
    show_portfolio,
)
from valutatrade_hub.logging_config import configure_logging
from valutatrade_hub.parser_service.updater import RatesUpdater
from valutatrade_hub.parser_service.storage import RatesStorage


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="", add_help=False)
    subparsers = parser.add_subparsers(dest="command")

    register_cmd = subparsers.add_parser("register")
    register_cmd.add_argument("--username", required=True)
    register_cmd.add_argument("--password", required=True)

    login_cmd = subparsers.add_parser("login")
    login_cmd.add_argument("--username", required=True)
    login_cmd.add_argument("--password", required=True)

    show_cmd = subparsers.add_parser("show-portfolio")
    show_cmd.add_argument("--base", default="USD")

    buy_cmd = subparsers.add_parser("buy")
    buy_cmd.add_argument("--currency", required=True)
    buy_cmd.add_argument("--amount", required=True, type=float)

    sell_cmd = subparsers.add_parser("sell")
    sell_cmd.add_argument("--currency", required=True)
    sell_cmd.add_argument("--amount", required=True, type=float)

    rate_cmd = subparsers.add_parser("get-rate")
    rate_cmd.add_argument("--from", dest="from_currency", required=True)
    rate_cmd.add_argument("--to", dest="to_currency", required=True)

    update_cmd = subparsers.add_parser("update-rates")
    update_cmd.add_argument("--source", choices=["coingecko", "exchangerate"])

    show_rates_cmd = subparsers.add_parser("show-rates")
    show_rates_cmd.add_argument("--currency")
    show_rates_cmd.add_argument("--top", type=int)
    show_rates_cmd.add_argument("--base")

    return parser


def _print_help() -> None:
    help_text = """
Доступные команды:
  register --username <str> --password <str>
  login --username <str> --password <str>
  show-portfolio [--base <str>]
  buy --currency <str> --amount <float>
  sell --currency <str> --amount <float>
  get-rate --from <str> --to <str>
  update-rates [--source <coingecko|exchangerate>]
  show-rates [--currency <str>] [--top <int>] [--base <str>]
  exit
"""
    print(textwrap.dedent(help_text).strip())


def _handle_register(args: argparse.Namespace) -> None:
    user = register_user(username=args.username, password=args.password)
    print(f"Пользователь '{user.username}' зарегистрирован (id={user.user_id}). "
          f"Войдите: login --username {user.username} --password ****")


def _handle_login(args: argparse.Namespace) -> None:
    user = login_user(username=args.username, password=args.password)
    print(f"Вы вошли как '{user.username}'")


def _handle_show_portfolio(args: argparse.Namespace) -> None:
    portfolio, rates_data, total = show_portfolio(base_currency=args.base)
    base = args.base.upper()
    if not portfolio.wallets:
        print("Ваш портфель пуст.")
        return

    table = PrettyTable(field_names=["Currency", "Balance", f"Value in {base}"])
    for code, wallet in portfolio.wallets.items():
        rate_key = f"{code}_{base}"
        rate = rates_data.get("pairs", {}).get(rate_key, {}).get("rate")
        value = wallet.balance * rate if rate is not None else None
        table.add_row([code, f"{wallet.balance:.4f}", f"{value:.2f}" if value else "N/A"])

    print(f"Портфель пользователя '{get_current_user().username}' (база: {base}):")
    print(table)
    print("-" * 33)
    print(f"ИТОГО: {total:.2f} {base}")


def _handle_buy(args: argparse.Namespace) -> None:
    session = get_current_user()
    if session.user_id is None:
        print("Сначала выполните login")
        return
    result = buy(
        user_id=session.user_id,
        currency_code=args.currency,
        amount=args.amount,
    )
    print(
        f"Покупка выполнена: {result['amount']:.4f} {result['currency']} "
        f"по курсу {result['rate']:.2f} {result['base']}/{result['currency']}"
    )
    print(f"Изменения в портфеле: {result['currency']}: было {result['before']:.4f} → стало {result['after']:.4f}")
    print(f"Оценочная стоимость покупки: {result['estimated_cost']:.2f} {result['base']}")


def _handle_sell(args: argparse.Namespace) -> None:
    session = get_current_user()
    if session.user_id is None:
        print("Сначала выполните login")
        return
    result = sell(
        user_id=session.user_id,
        currency_code=args.currency,
        amount=args.amount,
    )
    print(
        f"Продажа выполнена: {result['amount']:.4f} {result['currency']} "
        f"по курсу {result['rate']:.2f} {result['base']}/{result['currency']}"
    )
    print(f"Изменения в портфеле: {result['currency']}: было {result['before']:.4f} → стало {result['after']:.4f}")
    print(f"Оценочная выручка: {result['estimated_return']:.2f} {result['base']}")


def _handle_get_rate(args: argparse.Namespace) -> None:
    info = get_rate(args.from_currency, args.to_currency)
    updated_at = info["updated_at"]
    print(f"Курс {args.from_currency.upper()}→{args.to_currency.upper()}: {info['rate']:.8f} "
          f"(обновлено: {updated_at})")
    if info["reverse_rate"]:
        print(f"Обратный курс {args.to_currency.upper()}→{args.from_currency.upper()}: {info['reverse_rate']:.8f}")


def _handle_update_rates(args: argparse.Namespace) -> None:
    storage = RatesStorage()
    updater = RatesUpdater(storage=storage)
    result = updater.run_update(source=args.source)
    if result["errors"]:
        print("Update completed with errors. Check logs/parser.log for details.")
    else:
        print(f"Update successful. Total rates updated: {result['total']}."
              f" Last refresh: {result['last_refresh']}")


def _handle_show_rates(args: argparse.Namespace) -> None:
    storage = RatesStorage()
    rates_data = storage.read_rates()
    if not rates_data.get("pairs"):
        print("Локальный кеш курсов пуст. Выполните 'update-rates', чтобы загрузить данные.")
        return

    pairs = rates_data["pairs"]
    base_filter = args.base.upper() if args.base else None
    filtered: dict[str, Any] = {}
    if base_filter and base_filter != "USD":
        base_rate = pairs.get(f"{base_filter}_USD", {}).get("rate")
        if base_rate is None:
            print(f"Неизвестная базовая валюта '{base_filter}'")
            return
        for pair, info in pairs.items():
            code, to_code = pair.split("_", 1)
            if to_code != "USD":
                continue
            if args.currency and code != args.currency.upper():
                continue
            converted_rate = info["rate"] / base_rate
            filtered[f"{code}_{base_filter}"] = {
                "rate": converted_rate,
                "updated_at": info["updated_at"],
                "source": info.get("source"),
            }
        if not args.currency:
            filtered[f"{base_filter}_{base_filter}"] = {
                "rate": 1.0,
                "updated_at": rates_data.get("last_refresh"),
                "source": "Derived",
            }
    else:
        for pair, info in pairs.items():
            if base_filter and not pair.endswith(f"_{base_filter}"):
                continue
            if args.currency and not pair.startswith(args.currency.upper()):
                continue
            filtered[pair] = info

    if args.currency and not filtered:
        print(f"Курс для '{args.currency.upper()}' не найден в кеше.")
        return

    items = sorted(filtered.items(), key=lambda item: item[0])
    if args.top:
        items = sorted(items, key=lambda item: item[1]["rate"], reverse=True)[: args.top]

    table = PrettyTable(field_names=["Pair", "Rate", "Updated At", "Source"])
    for pair, info in items:
        table.add_row([pair, f"{info['rate']:.6f}", info["updated_at"], info.get("source")])

    print(f"Rates from cache (updated at {rates_data.get('last_refresh')}):")
    print(table)


def _dispatch(args: argparse.Namespace) -> None:
    try:
        if args.command == "register":
            _handle_register(args)
        elif args.command == "login":
            _handle_login(args)
        elif args.command == "show-portfolio":
            _handle_show_portfolio(args)
        elif args.command == "buy":
            _handle_buy(args)
        elif args.command == "sell":
            _handle_sell(args)
        elif args.command == "get-rate":
            _handle_get_rate(args)
        elif args.command == "update-rates":
            _handle_update_rates(args)
        elif args.command == "show-rates":
            _handle_show_rates(args)
        elif args.command in (None, "help"):
            _print_help()
        else:
            print("Неизвестная команда. Используйте 'help'.")
    except InsufficientFundsError as exc:
        print(str(exc))
    except CurrencyNotFoundError as exc:
        print(str(exc))
        print("Подсказка: используйте get-rate или show-rates для списка доступных кодов.")
    except ApiRequestError as exc:
        print(str(exc))
        print("Попробуйте повторить позже или проверьте сеть.")
    except ValueError as exc:
        print(str(exc))
    except PermissionError as exc:
        print(str(exc))


def run_cli() -> None:
    configure_logging()
    parser = _build_parser()

    if len(sys.argv) > 1:
        args = parser.parse_args(sys.argv[1:])
        _dispatch(args)
        return

    print("ValutaTrade Hub CLI. Введите 'help' для списка команд.")
    while True:
        try:
            raw = input("> ").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            break
        if not raw:
            continue
        if raw in {"exit", "quit"}:
            break
        if raw == "help":
            _print_help()
            continue

        args_list = shlex.split(raw, posix=False)
        args = parser.parse_args(args_list)
        _dispatch(args)
