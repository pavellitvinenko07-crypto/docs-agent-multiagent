import httpx
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters
from telegram.request import HTTPXRequest
from bot.handlers import start, handle_brief
from config.settings import TELEGRAM_BOT_TOKEN

def main():
    print("Запускаю Telegram-бота...")
    
    # Принудительно используем IPv4 и увеличиваем таймауты, чтобы VPN не блокировал
    custom_request = HTTPXRequest(
        httpx_kwargs={
            "transport": httpx.AsyncHTTPTransport(local_address="0.0.0.0"),
            "timeout": httpx.Timeout(30.0, read=30.0, write=30.0, pool=30.0)
        }
    )

    # Создаем приложение с нашим токеном и кастомным сетевым клиентом
    application = (
        ApplicationBuilder()
        .token(TELEGRAM_BOT_TOKEN)
        .request(custom_request)
        .build()
    )

    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_brief))

    # Запускаем бота в режиме polling
    application.run_polling()

if __name__ == "__main__":
    main()