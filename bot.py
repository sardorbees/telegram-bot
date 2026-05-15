import asyncio
import logging
import os

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.storage.memory import MemoryStorage

from handlers import user, purchase, admin
from utils.database import init_db

# Загружаем .env
load_dotenv()

# Логи
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

# Получаем токен из .env
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Проверка токена
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не задан! Проверьте файл .env")


async def main():
    # Инициализация базы данных
    await init_db()
    logger.info("База данных инициализирована")

    # Создание бота
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML
        )
    )

    # Создание диспетчера
    dp = Dispatcher(storage=MemoryStorage())

    # Подключение роутеров
    dp.include_router(admin.router)
    dp.include_router(user.router)
    dp.include_router(purchase.router)

    logger.info("Бот запускается...")

    # Удаляем webhook
    await bot.delete_webhook(drop_pending_updates=True)

    # Запуск polling
    await dp.start_polling(
        bot,
        allowed_updates=dp.resolve_used_update_types()
    )


if __name__ == "__main__":
    asyncio.run(main())