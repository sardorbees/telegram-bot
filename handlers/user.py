from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from utils.database import (
    register_user, get_user, update_user_phone,
    get_user_chances, get_user_purchases
)
from utils.keyboards import main_menu_keyboard, share_phone_keyboard, cancel_keyboard

router = Router()


class RegistrationStates(StatesGroup):
    waiting_phone = State()


WELCOME_TEXT = """
🎉 *Добро пожаловать в Delato5 промо-кампанию!*

🛒 Как участвовать:
1. Купите продукцию *Delato5*
2. Отсканируйте QR-код с чека (Soliq) или введите данные вручную
3. Получите шансы на участие в розыгрыше
4. Ждите результатов!

📌 *1 единица товара = 1 шанс на победу*

Нажмите кнопку ниже, чтобы поделиться номером телефона и начать участие.
"""

INFO_TEXT = """
ℹ️ *Информация о промо-кампании Delato5*

🏆 *Как получить шансы:*
• Купите продукцию Delato5 в магазине
• Сканируйте QR-код с чека (Soliq)
• Или введите номер чека вручную
• 1 единица товара = 1 шанс

📋 *Правила:*
• Каждый чек можно использовать только 1 раз
• QR-код должен быть с официального чека Soliq
• Подозрительные чеки проверяются вручную администратором

🎁 *Призы:*
• Объявляются отдельно в канале

❓ *Вопросы?*
Нажмите кнопку "Поддержка" для связи с администратором.
"""


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    user = await get_user(message.from_user.id)

    await register_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username or "",
        full_name=message.from_user.full_name or ""
    )

    if not user or not user.get("phone"):
        await message.answer(
            WELCOME_TEXT,
            parse_mode="Markdown"
        )
        await message.answer(
            "📱 Для начала, пожалуйста, поделитесь вашим номером телефона:",
            reply_markup=share_phone_keyboard()
        )
        await state.set_state(RegistrationStates.waiting_phone)
    else:
        chances = await get_user_chances(message.from_user.id)
        await message.answer(
            f"👋 С возвращением, *{message.from_user.first_name}*!\n\n"
            f"🎟️ Ваших шансов: *{chances}*\n\n"
            "Выберите действие:",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )


@router.message(RegistrationStates.waiting_phone, F.contact)
async def process_phone_contact(message: Message, state: FSMContext):
    phone = message.contact.phone_number
    if not phone.startswith("+"):
        phone = "+" + phone

    await update_user_phone(message.from_user.id, phone)
    await state.clear()

    await message.answer(
        f"✅ *Отлично! Вы зарегистрированы!*\n\n"
        f"📱 Ваш номер: `{phone}`\n\n"
        f"Теперь вы можете сканировать QR-коды с чеков и участвовать в розыгрыше!",
        parse_mode="Markdown",
        reply_markup=main_menu_keyboard()
    )


@router.message(RegistrationStates.waiting_phone, F.text == "❌ Отмена")
async def cancel_registration(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Вы можете поделиться номером позже через команду /start",
        reply_markup=main_menu_keyboard()
    )


@router.message(RegistrationStates.waiting_phone)
async def process_phone_text(message: Message, state: FSMContext):
    text = message.text or ""
    # Accept manually typed phone
    import re
    phone_pattern = re.compile(r'^\+?[78]?\d{9,10}$')
    clean = re.sub(r'[\s\-\(\)]', '', text)

    if phone_pattern.match(clean):
        if not clean.startswith("+"):
            clean = "+998" + clean[-9:] if len(clean) >= 9 else clean
        await update_user_phone(message.from_user.id, clean)
        await state.clear()
        await message.answer(
            f"✅ *Регистрация завершена!*\n📱 Ваш номер: `{clean}`",
            parse_mode="Markdown",
            reply_markup=main_menu_keyboard()
        )
    else:
        await message.answer(
            "❌ Неверный формат номера. Пожалуйста, нажмите кнопку '📱 Поделиться номером' "
            "или введите номер в формате: +998XXXXXXXXX",
            reply_markup=share_phone_keyboard()
        )


@router.message(F.text == "🎟️ Мои шансы")
async def show_chances(message: Message):
    user = await get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала зарегистрируйтесь через /start")
        return

    chances = await get_user_chances(message.from_user.id)

    text = f"🎟️ *Ваши шансы в розыгрыше*\n\n"
    text += f"👤 {message.from_user.full_name}\n"
    text += f"🎯 Количество шансов: *{chances}*\n\n"

    if chances == 0:
        text += "😔 У вас пока нет шансов.\n\nСканируйте QR-код с чека или введите данные покупки!"
    elif chances < 5:
        text += "💪 Продолжайте покупки для увеличения шансов на победу!"
    else:
        text += "🔥 Отличный результат! Желаем победы!"

    await message.answer(text, parse_mode="Markdown")


@router.message(F.text == "📊 Мои покупки")
async def show_purchases(message: Message):
    purchases = await get_user_purchases(message.from_user.id)

    if not purchases:
        await message.answer(
            "📋 У вас ещё нет зарегистрированных покупок.\n\n"
            "Сканируйте QR-код с чека для начала!",
            reply_markup=main_menu_keyboard()
        )
        return

    text = f"📊 *Ваши покупки* ({len(purchases)} шт.)\n\n"
    for i, p in enumerate(purchases[:5], 1):
        status = "✅" if p["verified"] else "⏳"
        text += f"{status} *Покупка #{i}*\n"
        if p.get("store_name"):
            text += f"🏪 {p['store_name']}\n"
        if p.get("receipt_number"):
            text += f"🧾 Чек: `{p['receipt_number']}`\n"
        text += f"🎟️ Шансов: {p['chances_awarded']}\n"
        text += f"📅 {p['created_at'][:10]}\n\n"

    if len(purchases) > 5:
        text += f"_...и ещё {len(purchases) - 5} покупок_"

    await message.answer(text, parse_mode="Markdown")


@router.message(F.text == "ℹ️ Информация")
async def show_info(message: Message):
    await message.answer(INFO_TEXT, parse_mode="Markdown")


@router.message(F.text == "📞 Поддержка")
async def show_support(message: Message):
    await message.answer(
        "📞 *Поддержка Delato5*\n\n"
        "По всем вопросам обращайтесь:\n"
        "• Telegram: @delato5_support\n"
        "• Телефон: +998 XX XXX-XX-XX\n\n"
        "_Режим работы: Пн-Пт 9:00-18:00_",
        parse_mode="Markdown"
    )
