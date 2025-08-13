
import os, re
import httpx
from typing import Dict, Tuple, Optional, List
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

BOT_TOKEN = os.getenv("BOT_TOKEN", "PASTE_YOUR_TELEGRAM_TOKEN_HERE")

API_BASE = "https://api.exchangerate.host"

MAIN_MENU = ReplyKeyboardMarkup(
    [["/help", "/list"], ["/invert 100 USD/EUR", "/history USD/EUR"]],
    resize_keyboard=True
)

# Разрешаем любые коды валют (включая крипту)
CURRENCY_RE = re.compile(
    r"^\s*(?P<amount>-?\d+(?:[.,]\d+)?)\s*(?P<from>[A-Za-z0-9]{2,10})\s*(?:to|в|->|=)\s*(?P<to>[A-Za-z0-9]{2,10})\s*$",
    re.IGNORECASE
)
PAIR_RE = re.compile(r"(?i)^[A-Za-z0-9]{2,10}/[A-Za-z0-9]{2,10}$")

async def fetch_supported() -> Dict[str, str]:
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(f"{API_BASE}/symbols")
        r.raise_for_status()
        data = r.json().get("symbols", {})
        return {k.upper(): v.get("description", "") for k, v in data.items()}

async def convert_amount(amount: float, cur_from: str, cur_to: str) -> float:
    cur_from, cur_to = cur_from.upper(), cur_to.upper()
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{API_BASE}/convert", params={"from": cur_from, "to": cur_to, "amount": amount})
        r.raise_for_status()
        data = r.json()
        return float(data.get("result"))

async def get_rate_history(cur_from: str, cur_to: str, days: int = 7) -> List[Tuple[str, float]]:
    from datetime import date, timedelta
    end = date.today()
    start = end - timedelta(days=days)
    cur_from, cur_to = cur_from.upper(), cur_to.upper()
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(
            f"{API_BASE}/timeseries",
            params={
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "base": cur_from,
                "symbols": cur_to
            }
        )
        r.raise_for_status()
        data = r.json().get("rates", {})
        return sorted([(k, v[cur_to]) for k, v in data.items()])

def parse_query(s: str) -> Optional[Tuple[float, str, str]]:
    s = s.strip()
    m = CURRENCY_RE.match(s.replace(",", "."))
    if m:
        return float(m.group("amount")), m.group("from").upper(), m.group("to").upper()
    tokens = re.findall(r"[A-Za-z0-9]{2,10}|\d+(?:[.,]\d+)?", s)
    if len(tokens) >= 3 and tokens[0].isalnum() and tokens[2].isalnum():
        try:
            return float(tokens[1].replace(",", ".")), tokens[0].upper(), tokens[2].upper()
        except ValueError:
            return None
    return None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я конвертирую валюты и криптовалюты онлайн. Примеры:\n"
        "• 100 USD в EUR\n• 1 BTC to USD\n• 2500 jpy to rub\n"
        "• /list — список валют\n• /invert 100 USD/EUR\n• /history USD/EUR",
        reply_markup=MAIN_MENU
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Форматы:\n"
        "• 100 USD в EUR\n• 1 BTC to USD\n• usd 100 in eur\n\n"
        "Команды: /list, /invert <amount> <AAA/BBB>, /history <AAA/BBB>"
    )

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    symbols = await fetch_supported()
    text_lines = []
    for code, desc in sorted(symbols.items()):
        mark = " (crypto)" if "crypto" in desc.lower() or "cryptocurrency" in desc.lower() else ""
        text_lines.append(f"{code}{mark} — {desc}")
    await update.message.reply_text("\n".join(text_lines))

async def invert_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = update.message.text.split(maxsplit=1)
    if len(args) < 2:
        return await update.message.reply_text("Пример: /invert 100 USD/EUR")
    try:
        amount_s, pair = args[1].split()
    except ValueError:
        return await update.message.reply_text("Пример: /invert 100 USD/EUR")
    if not PAIR_RE.match(pair.upper()):
        return await update.message.reply_text("Формат пары: USD/EUR или BTC/USD")
    a_from, a_to = pair.upper().split("/")
    try:
        amount = float(amount_s.replace(",", "."))
    except ValueError:
        return await update.message.reply_text("Сумма должна быть числом.")
    try:
        result = await convert_amount(amount, a_to, a_from)
        await update.message.reply_text(f"{amount:g} {a_to} → {result:,.2f} {a_from}".replace(",", " "))
    except Exception as e:
        await update.message.reply_text(f"Ошибка конвертации: {e}")

async def history_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = update.message.text.split(maxsplit=1)
    if len(args) < 2 or not PAIR_RE.match(args[1].upper()):
        return await update.message.reply_text("Пример: /history USD/EUR или /history BTC/USD")
    a_from, a_to = args[1].upper().split("/")
    try:
        rows = await get_rate_history(a_from, a_to)
        if not rows:
            return await update.message.reply_text("Нет данных.")
        values = [v for _, v in rows]
        text = (
            f"Динамика {a_from}->{a_to} за {len(rows)} дн.\n"
            f"Мин: {min(values):.6f}\nМакс: {max(values):.6f}\n"
            f"Последний: {values[-1]:.6f}"
        )
        await update.message.reply_text(text)
    except Exception as e:
        await update.message.reply_text(f"Ошибка истории: {e}")

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    parsed = parse_query(update.message.text.strip())
    if not parsed:
        return await update.message.reply_text("Не понял запрос. Примеры: 100 USD в EUR, 1 BTC to USD, /help")
    amount, cur_from, cur_to = parsed
    try:
        res = await convert_amount(amount, cur_from, cur_to)
        await update.message.reply_text(f"{amount:g} {cur_from} → {res:,.2f} {cur_to}".replace(",", " "))
    except Exception as e:
        await update.message.reply_text(f"Ошибка конвертации: {e}")

async def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("list", list_cmd))
    app.add_handler(CommandHandler("invert", invert_cmd))
    app.add_handler(CommandHandler("history", history_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    print("✅ Bot запущен (polling)")
    await app.run_polling()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
