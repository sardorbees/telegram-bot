from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="📸 Сканировать QR-код"),
        KeyboardButton(text="✏️ Ввести данные вручную")
    )
    builder.row(
        KeyboardButton(text="🎟️ Мои шансы"),
        KeyboardButton(text="📊 Мои покупки")
    )
    builder.row(
        KeyboardButton(text="ℹ️ Информация"),
        KeyboardButton(text="📞 Поддержка")
    )
    return builder.as_markup(resize_keyboard=True)


def share_phone_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📱 Поделиться номером", request_contact=True))
    builder.add(KeyboardButton(text="❌ Отмена"))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def cancel_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="❌ Отмена"))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


def confirm_purchase_keyboard(purchase_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="✅ Подтвердить",
            callback_data=f"confirm_purchase:{purchase_id}"
        ),
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data="cancel_purchase"
        )
    )
    return builder.as_markup()


def admin_main_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="👥 Участники", callback_data="admin:users"),
        InlineKeyboardButton(text="📋 Покупки", callback_data="admin:purchases")
    )
    builder.row(
        InlineKeyboardButton(text="⏳ На проверке", callback_data="admin:pending"),
        InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats")
    )
    builder.row(
        InlineKeyboardButton(text="🎰 Провести розыгрыш", callback_data="admin:draw"),
        InlineKeyboardButton(text="📢 Рассылка", callback_data="admin:broadcast")
    )
    return builder.as_markup()


def admin_verify_keyboard(purchase_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="✅ Одобрить",
            callback_data=f"admin:approve:{purchase_id}"
        ),
        InlineKeyboardButton(
            text="❌ Отклонить",
            callback_data=f"admin:reject:{purchase_id}"
        )
    )
    builder.row(
        InlineKeyboardButton(text="◀️ Назад", callback_data="admin:pending")
    )
    return builder.as_markup()


def admin_users_nav_keyboard(offset: int, total: int, limit: int = 10) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    nav_buttons = []
    if offset > 0:
        nav_buttons.append(
            InlineKeyboardButton(text="◀️ Пред.", callback_data=f"admin:users_page:{offset - limit}")
        )
    if offset + limit < total:
        nav_buttons.append(
            InlineKeyboardButton(text="След. ▶️", callback_data=f"admin:users_page:{offset + limit}")
        )
    if nav_buttons:
        builder.row(*nav_buttons)
    builder.row(
        InlineKeyboardButton(text="◀️ Главное меню", callback_data="admin:main")
    )
    return builder.as_markup()


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
