import os
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from dotenv import load_dotenv

from utils.database import (
    get_all_users, get_stats, get_pending_purchases,
    verify_purchase, conduct_draw
)
from utils.keyboards import (
    admin_main_keyboard, admin_verify_keyboard,
    admin_users_nav_keyboard, main_menu_keyboard
)

load_dotenv()
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()]

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


class BroadcastState(StatesGroup):
    waiting_message = State()


class DrawState(StatesGroup):
    waiting_prize = State()


# ── Admin Access Filter ───────────────────────────────────────────────────────

@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return

    stats = await get_stats()
    text = (
        f"🔐 *Панель администратора Delato5*\n\n"
        f"👥 Участников: *{stats['total_users']}*\n"
        f"✅ Покупок подтверждено: *{stats['total_purchases']}*\n"
        f"🎟️ Всего шансов: *{stats['total_chances']}*\n"
        f"⏳ На проверке: *{stats['pending_purchases']}*"
    )
    await message.answer(text, parse_mode="Markdown", reply_markup=admin_main_keyboard())


# ── Stats ─────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:stats")
async def admin_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Доступ запрещён.")
        return

    stats = await get_stats()
    await callback.message.edit_text(
        f"📊 *Статистика кампании Delato5*\n\n"
        f"👥 Всего участников: *{stats['total_users']}*\n"
        f"✅ Проверенных покупок: *{stats['total_purchases']}*\n"
        f"🎟️ Всего шансов выдано: *{stats['total_chances']}*\n"
        f"⏳ Ожидают проверки: *{stats['pending_purchases']}*\n\n"
        f"📈 Среднее шансов/участник: "
        f"*{stats['total_chances'] / max(stats['total_users'], 1):.1f}*",
        parse_mode="Markdown",
        reply_markup=admin_main_keyboard()
    )
    await callback.answer()


# ── Users List ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:users")
async def admin_users(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    await show_users_page(callback, 0)


@router.callback_query(F.data.startswith("admin:users_page:"))
async def admin_users_page(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    offset = int(callback.data.split(":")[-1])
    await show_users_page(callback, offset)


async def show_users_page(callback: CallbackQuery, offset: int):
    limit = 10
    users = await get_all_users(limit=limit, offset=offset)
    stats = await get_stats()
    total = stats["total_users"]

    if not users:
        await callback.message.edit_text(
            "👥 Участников пока нет.",
            reply_markup=admin_main_keyboard()
        )
        await callback.answer()
        return

    text = f"👥 *Участники* (стр. {offset // limit + 1})\n\n"
    for u in users:
        name = u.get("full_name") or u.get("username") or "Без имени"
        username = f"@{u['username']}" if u.get("username") else "—"
        text += (
            f"👤 *{name}* ({username})\n"
            f"   📱 {u.get('phone', 'Нет') }\n"
            f"   🎟️ Шансов: {u['total_chances']} | "
            f"🛒 Покупок: {u['purchase_count']}\n\n"
        )

    await callback.message.edit_text(
        text,
        parse_mode="Markdown",
        reply_markup=admin_users_nav_keyboard(offset, total, limit)
    )
    await callback.answer()


# ── Pending Purchases ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:pending")
async def admin_pending(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    pending = await get_pending_purchases()

    if not pending:
        await callback.message.edit_text(
            "✅ Нет покупок, ожидающих проверки!",
            reply_markup=admin_main_keyboard()
        )
        await callback.answer()
        return

    # Show first pending purchase
    p = pending[0]
    name = p.get("full_name") or p.get("username") or "Без имени"
    text = (
        f"⏳ *Покупка на проверке* ({len(pending)} в очереди)\n\n"
        f"👤 Участник: *{name}*\n"
        f"📱 Телефон: {p.get('phone', 'Не указан')}\n"
        f"🧾 Чек: `{p.get('receipt_number', 'Н/Д')}`\n"
        f"🏪 Магазин: {p.get('store_name', 'Не указан')}\n"
        f"📦 Товаров: *{p['product_count']}*\n"
        f"🎟️ Шансов: *{p['chances_awarded']}*\n"
        f"📅 Дата: {p['created_at'][:16]}\n"
        f"🔧 Метод: {p['verification_method']}"
    )

    await callback.message.edit_text(
        text,
        parse_mode="Markdown",
        reply_markup=admin_verify_keyboard(p["id"])
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin:approve:"))
async def admin_approve(callback: CallbackQuery, bot):
    if not is_admin(callback.from_user.id):
        return

    purchase_id = int(callback.data.split(":")[-1])

    # Get purchase info before approving
    pending = await get_pending_purchases()
    purchase = next((p for p in pending if p["id"] == purchase_id), None)

    await verify_purchase(purchase_id, approved=True)

    if purchase:
        try:
            await bot.send_message(
                purchase["telegram_id"],
                f"✅ *Ваша покупка подтверждена!*\n\n"
                f"🎟️ Начислено шансов: *+{purchase['chances_awarded']}*\n\n"
                "Желаем победы в розыгрыше! 🍀",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    await callback.answer("✅ Покупка одобрена!", show_alert=True)

    # Show next pending
    remaining = await get_pending_purchases()
    if remaining:
        p = remaining[0]
        name = p.get("full_name") or "Без имени"
        await callback.message.edit_text(
            f"⏳ *Следующая на проверке* ({len(remaining)} осталось)\n\n"
            f"👤 {name} | 🧾 {p.get('receipt_number', 'Н/Д')}\n"
            f"🏪 {p.get('store_name', 'Н/Д')} | 📦 {p['product_count']} шт.",
            parse_mode="Markdown",
            reply_markup=admin_verify_keyboard(p["id"])
        )
    else:
        await callback.message.edit_text(
            "✅ Все покупки проверены!",
            reply_markup=admin_main_keyboard()
        )


@router.callback_query(F.data.startswith("admin:reject:"))
async def admin_reject(callback: CallbackQuery, bot):
    if not is_admin(callback.from_user.id):
        return

    purchase_id = int(callback.data.split(":")[-1])
    pending = await get_pending_purchases()
    purchase = next((p for p in pending if p["id"] == purchase_id), None)

    await verify_purchase(purchase_id, approved=False)

    if purchase:
        try:
            await bot.send_message(
                purchase["telegram_id"],
                "❌ *Ваша покупка отклонена*\n\n"
                "Причина: чек не прошёл проверку.\n"
                "Если вы считаете, что это ошибка, обратитесь в поддержку.",
                parse_mode="Markdown"
            )
        except Exception:
            pass

    await callback.answer("❌ Покупка отклонена!", show_alert=True)

    remaining = await get_pending_purchases()
    if remaining:
        p = remaining[0]
        await callback.message.edit_text(
            f"⏳ *Следующая на проверке* ({len(remaining)} осталось)\n\n"
            f"👤 {p.get('full_name', 'Н/Д')} | 🧾 {p.get('receipt_number', 'Н/Д')}",
            parse_mode="Markdown",
            reply_markup=admin_verify_keyboard(p["id"])
        )
    else:
        await callback.message.edit_text(
            "✅ Все покупки проверены!",
            reply_markup=admin_main_keyboard()
        )


# ── Draw ──────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:draw")
async def admin_draw_prompt(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return

    await callback.message.answer(
        "🎰 *Проведение розыгрыша*\n\n"
        "Введите описание приза (например: 'Смартфон iPhone 15'):",
        parse_mode="Markdown"
    )
    await state.set_state(DrawState.waiting_prize)
    await callback.answer()


@router.message(DrawState.waiting_prize, F.text)
async def conduct_giveaway(message: Message, state: FSMContext, bot):
    if not is_admin(message.from_user.id):
        return

    prize = message.text.strip()
    await state.clear()

    result = await conduct_draw(prize=prize)

    if not result:
        await message.answer(
            "❌ Невозможно провести розыгрыш: нет участников с шансами."
        )
        return

    winner = result["winner"]
    chance = result["chance"]
    total = result["total_chances"]

    winner_name = winner.get("full_name") or winner.get("username") or "Участник"
    winner_username = f"@{winner['username']}" if winner.get("username") else "—"

    # Notify admin
    await message.answer(
        f"🎉 *РОЗЫГРЫШ ЗАВЕРШЁН!*\n\n"
        f"🏆 Приз: *{prize}*\n"
        f"🎟️ Всего шансов: *{total}*\n"
        f"🎯 Выигрышный шанс: *#{chance['chance_number']}*\n\n"
        f"👤 Победитель: *{winner_name}*\n"
        f"💬 Username: {winner_username}\n"
        f"📱 Телефон: {winner.get('phone', 'Не указан')}\n"
        f"🆔 Telegram ID: `{winner['telegram_id']}`",
        parse_mode="Markdown"
    )

    # Notify winner
    try:
        await bot.send_message(
            winner["telegram_id"],
            f"🎉 *ПОЗДРАВЛЯЕМ! ВЫ ВЫИГРАЛИ!*\n\n"
            f"🏆 Приз: *{prize}*\n"
            f"🎟️ Ваш выигрышный шанс: *#{chance['chance_number']}*\n\n"
            "Свяжитесь с нами для получения приза: @delato5_support",
            parse_mode="Markdown"
        )
    except Exception as e:
        await message.answer(f"⚠️ Не удалось уведомить победителя: {e}")


# ── Broadcast ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:broadcast")
async def admin_broadcast_prompt(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return

    await callback.message.answer(
        "📢 *Рассылка сообщений*\n\n"
        "Введите текст для рассылки всем участникам:\n"
        "_(поддерживается Markdown форматирование)_",
        parse_mode="Markdown"
    )
    await state.set_state(BroadcastState.waiting_message)
    await callback.answer()


@router.message(BroadcastState.waiting_message, F.text)
async def do_broadcast(message: Message, state: FSMContext, bot):
    if not is_admin(message.from_user.id):
        return

    broadcast_text = message.text
    await state.clear()

    users = await get_all_users(limit=10000)
    sent = 0
    failed = 0

    status_msg = await message.answer(f"📢 Отправка... 0/{len(users)}")

    for i, user in enumerate(users, 1):
        try:
            await bot.send_message(
                user["telegram_id"],
                f"📢 *Сообщение от Delato5:*\n\n{broadcast_text}",
                parse_mode="Markdown"
            )
            sent += 1
        except Exception:
            failed += 1

        if i % 10 == 0:
            try:
                await status_msg.edit_text(f"📢 Отправка... {i}/{len(users)}")
            except Exception:
                pass

    await status_msg.edit_text(
        f"✅ *Рассылка завершена*\n\n"
        f"✅ Отправлено: {sent}\n"
        f"❌ Ошибок: {failed}",
        parse_mode="Markdown"
    )


# ── Navigation ────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:main")
async def admin_main(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    stats = await get_stats()
    await callback.message.edit_text(
        f"🔐 *Панель администратора Delato5*\n\n"
        f"👥 Участников: *{stats['total_users']}*\n"
        f"✅ Покупок: *{stats['total_purchases']}*\n"
        f"🎟️ Шансов: *{stats['total_chances']}*\n"
        f"⏳ На проверке: *{stats['pending_purchases']}*",
        parse_mode="Markdown",
        reply_markup=admin_main_keyboard()
    )
    await callback.answer()


@router.callback_query(F.data == "admin:purchases")
async def admin_purchases(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    from utils.database import get_pending_purchases
    import aiosqlite, os
    DB_PATH = os.getenv("DB_PATH", "delato5.db")

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT p.*, u.full_name, u.username
            FROM purchases p
            JOIN users u ON p.telegram_id = u.telegram_id
            ORDER BY p.created_at DESC
            LIMIT 10
        """) as cursor:
            rows = await cursor.fetchall()
            purchases = [dict(r) for r in rows]

    if not purchases:
        await callback.message.edit_text("📋 Покупок нет.", reply_markup=admin_main_keyboard())
        await callback.answer()
        return

    text = "📋 *Последние покупки*\n\n"
    for p in purchases:
        status = "✅" if p["verified"] else "⏳"
        name = p.get("full_name") or p.get("username") or "—"
        text += (
            f"{status} *{name}* | {p.get('receipt_number', 'Н/Д')}\n"
            f"   🏪 {p.get('store_name', 'Н/Д')} | 🎟️ {p['chances_awarded']} шансов\n\n"
        )

    await callback.message.edit_text(
        text, parse_mode="Markdown", reply_markup=admin_main_keyboard()
    )
    await callback.answer()
