# Практичный пример, как пользоваться API

Тут мнимальный дискордовский бот, показывающий, как стороннее приложение работает с API экономики Ботбанка.
Можешь смело брать [bot.py](bot.py) как отправную точку своего приложения.

## Что он показывает

| Команда | Эндпоинт | Нужна привязка? |
|---|---|---|
| `/demo top` | `GET /v1/economy/leaderboard` | нет |
| `/demo market` | `GET /v1/marketplace/listings` | нет |
| `/demo orders` | `GET /v1/marketplace/orders` | нет |
| `/demo items [kind] [rarity]` | `GET /v1/items` | нет |
| `/demo item <id>` | `GET /v1/items/{id}` + `/market-history` | нет |
| `/demo collections` | `GET /v1/cards/collections` | нет |
| `/demo shop` | `GET /v1/shop/listings` | нет |
| `/demo balance` | `GET /v1/users/{id}/balance` | **да** |
| `/demo portfolio` | `GET /v1/users/{id}/holdings` | **да** |
| `/demo history` | `GET /v1/users/{id}/transactions` | **да** |

Плюс обработка ошибок, которая по правде говоря, нужна каждому приложению: 
> `not_linked` - попросить пользователя выполнить `/api link`
> `rate_limited` - подождать `Retry-After` секунд
> `api_disabled` - "попробуйте позже, API сдох".

## Настройка

1. **Получи креды у Нака** - API-ключ, сервисный токен Cloudflare (как это происходит см. [Настройка](setup)).

2. **Создай само дискорд-бота** на discord.com/developers, добавь бота,
   скопируй его токен, пригласи на свой сервер со скоупом
   `applications.commands`.

3. **НЕ СЛЕЙ КРЕДЫ**: `copy .env.example .env`, впиши токен бота и API-ключ
   А также `CF_ACCESS_CLIENT_ID` / `CF_ACCESS_CLIENT_SECRET` (твой сервисный токен Cloudflare) и `API_BASE_URL`.

4. **Поехали.**:

   ```
   pip install -r requirements.txt
   python bot.py
   ```

5. **"Флоу" согласия**: `/demo top` работает сразу. Для `/demo balance` каждый
   пользователь должен сначала выполнить `/api link demo-bot` на сервере с
   основным ботом - это и есть "флоу" согласия. Без него API отвечает
   403 `not_linked`.