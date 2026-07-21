import os

import aiohttp
import discord
from dotenv import load_dotenv

load_dotenv()

API_BASE = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
API_KEY = os.getenv("API_KEY", "")
CF_ACCESS_CLIENT_ID = os.getenv("CF_ACCESS_CLIENT_ID", "")
CF_ACCESS_CLIENT_SECRET = os.getenv("CF_ACCESS_CLIENT_SECRET", "")
APP_NAME = os.getenv("APP_NAME", "demo-bot")

TEXT = {
    "NOT_LINKED": (
        "Вы ещё не дали этому приложению доступ к вашим данным.\n"
        "Выполните `/api link {app}` на сервере с ботбанком и повторите."
    ),
    "RATE_LIMITED": "Слишком много запросов. Попробуйте через {s} сек.",
    "API_DOWN": "API сейчас недоступно, попробуйте позже.",
    "GENERIC_ERROR": "Ошибка API: {message}",
    "NO_TRANSACTIONS": "Транзакций не найдено.",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, retry_after: int = 0):
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


class ApiClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url
        self.headers = {"Authorization": f"Bearer {api_key}"}
        if CF_ACCESS_CLIENT_ID and CF_ACCESS_CLIENT_SECRET:
            self.headers["CF-Access-Client-Id"] = CF_ACCESS_CLIENT_ID
            self.headers["CF-Access-Client-Secret"] = CF_ACCESS_CLIENT_SECRET
        self._session: aiohttp.ClientSession | None = None

    async def _get(self, path: str, params: dict | None = None) -> dict:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        async with self._session.get(
            self.base_url + path, params=params, headers=self.headers
        ) as resp:
            body = await resp.json(content_type=None)
            if resp.status == 200:
                return body
            error = (body or {}).get("error", {})
            raise ApiError(
                status=resp.status,
                code=error.get("code", "unknown"),
                message=error.get("message", "no details"),
                retry_after=int(resp.headers.get("Retry-After", 0)),
            )

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    # --- read:economy ---
    async def leaderboard(self, limit=10, offset=0):
        return await self._get(
            "/v1/economy/leaderboard", {"limit": limit, "offset": offset}
        )
    async def stocks(self):
        return await self._get("/v1/stocks")

    async def stock_history(self, party_id: str, limit=10):
        return await self._get(f"/v1/stocks/{party_id}/history", {"limit": limit})

    async def market_listings(self, limit=10):
        return await self._get("/v1/marketplace/listings", {"limit": limit})

    async def market_orders(self, limit=10):
        return await self._get("/v1/marketplace/orders", {"limit": limit})

    async def items(self, limit=20, kind: str | None = None, rarity: str | None = None):
        params = {"limit": limit}
        if kind:
            params["kind"] = kind
        if rarity:
            params["rarity"] = rarity
        return await self._get("/v1/items", params)

    async def item(self, item_id: str):
        return await self._get(f"/v1/items/{item_id}")

    async def item_market_history(self, item_id: str, limit=10):
        return await self._get(f"/v1/items/{item_id}/market-history", {"limit": limit})

    async def card_collections(self):
        return await self._get("/v1/cards/collections")

    async def card_collection(self, collection_id: str):
        return await self._get(f"/v1/cards/collections/{collection_id}")

    async def shop_listings(self):
        return await self._get("/v1/shop/listings")

    # --- read:user ---
    async def balance(self, user_id: int):
        return await self._get(f"/v1/users/{user_id}/balance")

    async def holdings(self, user_id: int):
        return await self._get(f"/v1/users/{user_id}/holdings")

    async def transactions(self, user_id: int, limit=5):
        return await self._get(f"/v1/users/{user_id}/transactions", {"limit": limit})




api = ApiClient(API_BASE, API_KEY)
bot = discord.Bot()
demo = bot.create_group("demo", "Демонстрация API экономики Булджать")


def error_text(e: ApiError) -> str:
    if e.code == "not_linked":
        return TEXT["NOT_LINKED"].format(app=APP_NAME)
    if e.code == "rate_limited":
        return TEXT["RATE_LIMITED"].format(s=e.retry_after)
    if e.code == "api_disabled" or e.status == 503:
        return TEXT["API_DOWN"]
    return TEXT["GENERIC_ERROR"].format(message=e.message)


@demo.command(name="top", description="Топ-10 по балансу")
async def top(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.leaderboard(limit=10)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    lines = [
        f"`{e['rank']:>2}.` **{e['username']}** - {e['balance']:,.2f}"
        for e in data["entries"]
    ]
    embed = discord.Embed(
        title=f"Топ по балансу (всего игроков: {data['total']})",
        description="\n".join(lines),
        color=discord.Color.gold(),
    )
    await ctx.respond(embed=embed)


@demo.command(name="market", description="Открытые лоты на торговой площадке")
async def market(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.market_listings(limit=10)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    lines = [
        f"• `{l['item_id']}` - {l['price']:,.2f}" for l in data["listings"]
    ]
    embed = discord.Embed(
        title=f"Торговая площадка (открытых лотов: {data['total']})",
        description="\n".join(lines) or "Лотов нет.",
        color=discord.Color.green(),
    )
    await ctx.respond(embed=embed)


@demo.command(name="orders", description="Открытые ордера на покупку")
async def orders(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.market_orders(limit=10)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    lines = [
        f"• **{o['item_name']}** - до {o['max_price']:,.2f} "
        f"(осталось: {o['quantity_remaining']})"
        for o in data["orders"]
    ]
    embed = discord.Embed(
        title=f"Ордера на покупку (всего: {data['total']})",
        description="\n".join(lines) or "Ордеров нет.",
        color=discord.Color.green(),
    )
    await ctx.respond(embed=embed)


@demo.command(name="items", description="Каталог предметов")
async def items(
    ctx: discord.ApplicationContext,
    kind: discord.Option(
        str, "Тип предмета", choices=["NORMAL", "CASE", "KEY", "CARD"], required=False
    ) = None,
    rarity: discord.Option(
        str,
        "Редкость",
        choices=["COMMON", "UNCOMMON", "RARE", "EPIC", "LEGENDARY", "MYTHIC"],
        required=False,
    ) = None,
):
    await ctx.defer()
    try:
        data = await api.items(limit=15, kind=kind, rarity=rarity)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    lines = [
        f"• **{i['name']}** [{i['rarity']}] `{i['item_id']}`"
        for i in data["items"]
    ]
    embed = discord.Embed(
        title=f"Каталог предметов (всего: {data['total']})",
        description="\n".join(lines) or "Ничего не найдено.",
        color=discord.Color.blurple(),
    )
    await ctx.respond(embed=embed)


@demo.command(name="item", description="Один предмет: детали и последние продажи")
async def item(
    ctx: discord.ApplicationContext,
    item_id: discord.Option(str, "ID предмета из /demo items"),
):
    await ctx.defer()
    try:
        data = await api.item(item_id)
        history = await api.item_market_history(item_id, limit=5)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    embed = discord.Embed(
        title=f"{data['name']} [{data['rarity']}]",
        description=data.get("description") or "Без описания.",
        color=discord.Color.blurple(),
    )
    embed.add_field(name="Тип", value=data["kind"])
    if data.get("collection_name"):
        embed.add_field(name="Коллекция", value=data["collection_name"])
    sales = [
        f"{p['price']:,.2f} - {p['filled_at']}" for p in history["points"]
    ]
    embed.add_field(
        name="Последние продажи",
        value="\n".join(sales) or "Продаж ещё не было.",
        inline=False,
    )
    if data.get("icon_url"):
        embed.set_thumbnail(url=data["icon_url"])
    await ctx.respond(embed=embed)


@demo.command(name="collections", description="Коллекции карточек")
async def collections(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.card_collections()
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    lines = [
        f"• **{c['name']}** - карт: {c['card_count']} `{c['collection_id']}`"
        for c in data["collections"]
    ]
    embed = discord.Embed(
        title="Коллекции карточек",
        description="\n".join(lines) or "Коллекций нет.",
        color=discord.Color.purple(),
    )
    await ctx.respond(embed=embed)


@demo.command(name="shop", description="Магазин - активные предложения")
async def shop(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.shop_listings()
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    lines = [
        f"• **{l['item_name']}** [{l['rarity']}] - {l['price']:,.2f}"
        for l in data["listings"]
    ]
    embed = discord.Embed(
        title="Магазин",
        description="\n".join(lines) or "Магазин пуст.",
        color=discord.Color.gold(),
    )
    await ctx.respond(embed=embed)


@demo.command(name="balance", description="Ваш баланс (нужна привязка /api link)")
async def balance(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.balance(ctx.author.id)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    await ctx.respond(
        f"Баланс **{data['username']}**: {data['balance']}"
    )

@demo.command(name="history", description="Последние транзакции (нужна привязка)")
async def history(ctx: discord.ApplicationContext):
    await ctx.defer()
    try:
        data = await api.transactions(ctx.author.id, limit=5)
    except ApiError as e:
        await ctx.respond(error_text(e))
        return
    me = str(ctx.author.id)
    lines = []
    for t in data["transactions"]:
        arrow = "📤" if t["from_id"] == me and t["from_type"] == "user" else "📥"
        lines.append(f"{arrow} {t['amount']:,.2f} - {t['description'] or 'без описания'}")
    await ctx.respond(
        "\n".join(lines) or TEXT["NO_TRANSACTIONS"]
    )


if __name__ == "__main__":
    token = os.environ["DEMO_BOT_TOKEN"]
    if not API_KEY:
        raise SystemExit("API_KEY не задан - получи ключ у Нака (см. README)")
    bot.run(token)
