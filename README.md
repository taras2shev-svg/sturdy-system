
# Telegram Currency & Crypto Converter Bot

Бот конвертирует валюты и криптовалюты в реальном времени с помощью публичного API ExchangeRate.host.

## Возможности
- Примеры запросов: `100 USD в EUR`, `1 BTC to USD`, `2500 jpy to rub`
- Команды:
  - `/list` — список всех валют (фиат + крипто)
  - `/invert 100 USD/EUR` — обратная конвертация
  - `/history USD/EUR` — курс за 7 дней

## Локальный запуск
1) Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```
2) Установите переменную окружения `BOT_TOKEN` или вставьте токен в bot.py.
3) Запустите:
   ```bash
   python bot.py
   ```

## Деплой на Render (24/7)
1) Загрузите проект на GitHub.
2) На https://render.com создайте **New → Web Service**.
3) Build Command:
   ```
   pip install -r requirements.txt
   ```
4) Start Command:
   ```
   bash start.sh
   ```
5) Environment Variables:
   - `BOT_TOKEN` — токен от BotFather

После деплоя бот будет онлайн и готов к работе.
