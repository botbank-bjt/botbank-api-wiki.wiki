# Первый пинг

Тут уже цель убедиться, что выданные креды рабочие, прежде чем писать хоть строчку
логики. Проверяем в два шага. Самый базовый, проверим сначала "жив ли сервер", потом "пускают ли
меня".

Везде ниже подставь свои значения:

- `https://api.<домен>` - базовый URL из расшифрованного файла с кредами;
- `bjt_live_...` - твой API-ключ;
- `<client-id>` / `<client-secret>` - сервисный токен Cloudflare.

## Шаг 1. `/health` - сервер вообще жив?

Этот эндпоинт не требует ни ключа, ни скоупов, но сервисный токен Cloudflare
нужен всё равно - без него запрос не пройдёт границу Cloudflare.

PowerShell (обрати внимание: `curl.exe`, не `curl` - в PowerShell `curl` это
алиас на немного команду):

```powershell
curl.exe https://api.<домен>/health `
  -H "CF-Access-Client-Id: <client-id>" `
  -H "CF-Access-Client-Secret: <client-secret>"
```

Ожидаемый ответ:

```json
{"status": "ok", "database": "up", "version": "0.1.0", "env": "prod"}
```

Если вместо этого пришла HTML-страница Cloudflare или 401/403 - проблема в
сервисном токене, смотри часть "Если не работает" ниже.

## Шаг 2. `/v1/ping` - а ключ валиден?

`GET /v1/ping` - так скажем, специальный "smoke-эндпоинт". Он прогоняет запрос через весь
конвейер (сервисный токен => API-ключ => статус приложения => rate limit =>
скоуп `read:economy`) и не возвращает никаких данных, кроме подтверждения.

```powershell
curl.exe https://api.<домен>/v1/ping `
  -H "Authorization: Bearer bjt_live_..." `
  -H "CF-Access-Client-Id: <client-id>" `
  -H "CF-Access-Client-Secret: <client-secret>"
```

Ожидаемый ответ:

```json
{"pong": true, "app": "имя-твоего-приложения"}
```

Если в значении `app` стоит имя твоего приложения - всё, креды рабочие, можно
переходить к [справочнику эндпоинтов](scopes-endpoints).

## Тот же пример на питоне

```python
import requests

BASE = "https://api.<домен>"
HEADERS = {
    "Authorization": "Bearer bjt_live_...",
    "CF-Access-Client-Id": "<client-id>",
    "CF-Access-Client-Secret": "<client-secret>",
}

r = requests.get(f"{BASE}/v1/ping", headers=HEADERS, timeout=10)
print(r.status_code, r.json())
# 200 {'pong': True, 'app': 'имя-твоего-приложения'}
```

В реальном приложении ключи, разумеется, не в коде, а в `.env` или же
переменных окружения.

## Если не работает

| Беда | Причина | Что делать |
|---|---|---|
| HTML-страница Cloudflare, редирект на логин | Не переданы или неверны `CF-Access-Client-Id`/`-Secret` | Проверь ещё разок оба заголовка, скопируй значения заново из расшифрованного файла |
| `401 access_required` | Запрос дошёл до API, но подпись Cloudflare не прошла проверку | Почти всегда в этом виноват неверный сервисный токен. Если уверен, что всё верно - к Наку с `X-Request-Id` |
| `401 invalid_key` | API-ключ отсутствует, опечатан или отозван | Проверь, что заголовок именно `Authorization: Bearer <ключ>`, без лишних пробелов и кавычек |
| `403 missing_scope` | Ключ валиден, но нет скоупа `read:economy` | К Наку - видимо, скоупы выданы не те |
| Таймаут / connection refused | Неверный базовый URL | Сверь адрес с файлом кредов |

Полный разбор всех кодов в [Ошибки и отладка](errors-debugging).
