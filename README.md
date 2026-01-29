# ValutaTrade Hub

Консольное приложение для симуляции валютного кошелька.

## Запуск

```bash
make install
make project
```

## Команды CLI

```bash
register --username alice --password 1234
login --username alice --password 1234
show-portfolio
buy --currency BTC --amount 0.05
sell --currency BTC --amount 0.01
get-rate --from USD --to BTC
update-rates
show-rates --top 2
```


## Кеш курсов и TTL

`data/rates.json` используется как кеш, TTL задается в `SettingsLoader` (`RATES_TTL_SECONDS`).
Если кеш устарел, Core Service использует заглушку, а Parser Service обновляет данные из API.

При регистрации создается пустой портфель без кошельков.

## Parser Service

Для ExchangeRate-API требуется ключ:

```bash
setx EXCHANGERATE_API_KEY "YOUR_KEY"
```

Команды:

- `update-rates` — обновить курсы из внешних API.
- `show-rates` — показать данные из кеша.

## Примеры ошибок

- Неверный пароль: `Неверный пароль`
- Неизвестная валюта: `Неизвестная валюта 'ABC'`
- Недостаточно средств: `Недостаточно средств: доступно ...`

## asciinema

asciinema: https://asciinema.org/a/1UMrmsXnFxvr5MDb
