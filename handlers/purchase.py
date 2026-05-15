from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, PhotoSize
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from utils.database import (
    get_user, add_purchase, get_user_chances,
    is_qr_used, mark_qr_used
)
from utils.soliq import verify_soliq_qr, hash_qr, count_delato5_items, parse_qr_data
from utils.keyboards import main_menu_keyboard, cancel_keyboard, confirm_purchase_keyboard

router = Router()


class QRStates(StatesGroup):
    waiting_qr_text = State()
    waiting_confirmation = State()


class ManualStates(StatesGroup):
    waiting_receipt_number = State()
    waiting_store_name = State()
    waiting_product_count = State()
    confirming = State()


# ── QR Code Flow ─────────────────────────────────────────────────────────────

@router.message(F.text == "📸 Сканировать QR-код")
async def ask_qr(message: Message, state: FSMContext):
    user = await get_user(message.from_user.id)
    if not user or not user.get("phone"):
        await message.answer("⚠️ Сначала зарегистрируйтесь через /start")
        return

    await state.set_state(QRStates.waiting_qr_text)
    await message.answer(
        "📸 *Как отправить QR-код:*\n\n"
        "1️⃣ Откройте приложение камеры\n"
        "2️⃣ Отсканируйте QR-код с чека Soliq\n"
        "3️⃣ Скопируйте ссылку и отправьте сюда\n\n"
        "_Или просто введите текст QR-кода (ссылку с чека)_",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(QRStates.waiting_qr_text, F.text)
async def process_qr_text(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено.", reply_markup=main_menu_keyboard())
        return

    qr_text = message.text.strip()

    if len(qr_text) < 10:
        await message.answer(
            "❌ Текст QR-кода слишком короткий. "
            "Убедитесь, что вы скопировали полную ссылку с чека."
        )
        return

    processing_msg = await message.answer("⏳ Проверяю чек в системе Soliq...")

    # Check if QR already used
    qr_hash = hash_qr(qr_text)
    if await is_qr_used(qr_hash):
        await processing_msg.edit_text(
            "⚠️ *Этот QR-код уже был использован ранее.*\n\n"
            "Каждый чек можно зарегистрировать только один раз.",
            parse_mode="Markdown"
        )
        await state.clear()
        await message.answer("Выберите действие:", reply_markup=main_menu_keyboard())
        return

    # Verify via Soliq
    result = await verify_soliq_qr(qr_text)

    if not result["success"]:
        await processing_msg.edit_text(
            f"❌ *Ошибка проверки чека*\n\n{result['error']}\n\n"
            "Попробуйте ввести данные вручную.",
            parse_mode="Markdown"
        )
        await state.clear()
        await message.answer("Выберите действие:", reply_markup=main_menu_keyboard())
        return

    data = result["data"]
    product_count = count_delato5_items(data.get("items", []))

    # Save state for confirmation
    await state.update_data(
        qr_text=qr_text,
        qr_hash=qr_hash,
        receipt_number=data.get("receipt_number", ""),
        store_name=data.get("store_name", ""),
        amount=data.get("amount", 0),
        date=data.get("date", ""),
        product_count=product_count,
        verified=result.get("verified", False),
        method=result.get("method", "qr")
    )

    await processing_msg.edit_text(
        f"✅ *Чек найден!*\n\n"
        f"🏪 Магазин: {data.get('store_name', 'Не указан')}\n"
        f"🧾 Номер чека: `{data.get('receipt_number', 'Н/Д')}`\n"
        f"💰 Сумма: {data.get('amount', 0):,.0f} сум\n"
        f"📅 Дата: {data.get('date', 'Н/Д')}\n"
        f"📦 Товаров Delato5: *{product_count} шт.*\n"
        f"🎟️ Шансов будет начислено: *{product_count}*\n\n"
        "Подтвердить регистрацию покупки?",
        parse_mode="Markdown",
        reply_markup=confirm_purchase_keyboard(0)
    )
    await state.set_state(QRStates.waiting_confirmation)


@router.callback_query(QRStates.waiting_confirmation, F.data.startswith("confirm_purchase:"))
async def confirm_qr_purchase(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    purchase_id = await add_purchase(
        telegram_id=callback.from_user.id,
        qr_data=data["qr_text"],
        receipt_number=data.get("receipt_number"),
        store_name=data.get("store_name"),
        product_count=data["product_count"],
        purchase_amount=data.get("amount", 0),
        purchase_date=data.get("date"),
        verified=data.get("verified", False),
        verification_method=data.get("method", "qr")
    )

    if purchase_id:
        await mark_qr_used(data["qr_hash"], callback.from_user.id)
        total_chances = await get_user_chances(callback.from_user.id)

        await callback.message.edit_text(
            f"🎉 *Покупка зарегистрирована!*\n\n"
            f"✅ Начислено шансов: *+{data['product_count']}*\n"
            f"🎟️ Всего шансов: *{total_chances}*\n\n"
            "Желаем победы в розыгрыше! 🍀",
            parse_mode="Markdown"
        )
    else:
        await callback.message.edit_text("❌ Ошибка регистрации. Попробуйте позже.")

    await callback.message.answer("Выберите действие:", reply_markup=main_menu_keyboard())
    await callback.answer()


@router.callback_query(F.data == "cancel_purchase")
async def cancel_purchase_cb(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Регистрация отменена.")
    await callback.message.answer("Выберите действие:", reply_markup=main_menu_keyboard())
    await callback.answer()


# ── Manual Entry Flow ─────────────────────────────────────────────────────────

@router.message(F.text == "✏️ Ввести данные вручную")
async def start_manual(message: Message, state: FSMContext):
    user = await get_user(message.from_user.id)
    if not user or not user.get("phone"):
        await message.answer("⚠️ Сначала зарегистрируйтесь через /start")
        return

    await state.set_state(ManualStates.waiting_receipt_number)
    await message.answer(
        "✏️ *Ручной ввод данных покупки*\n\n"
        "📝 Введите номер чека (фискальный номер):\n"
        "_Пример: 12345678_",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(ManualStates.waiting_receipt_number, F.text)
async def process_receipt_number(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено.", reply_markup=main_menu_keyboard())
        return

    await state.update_data(receipt_number=message.text.strip())
    await state.set_state(ManualStates.waiting_store_name)
    await message.answer(
        "🏪 Введите название магазина:\n_Пример: Korzinka, Makro, Havas_",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(ManualStates.waiting_store_name, F.text)
async def process_store_name(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено.", reply_markup=main_menu_keyboard())
        return

    await state.update_data(store_name=message.text.strip())
    await state.set_state(ManualStates.waiting_product_count)
    await message.answer(
        "📦 Сколько единиц товара *Delato5* вы купили?\n"
        "_Введите число (например: 2)_",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )


@router.message(ManualStates.waiting_product_count, F.text)
async def process_product_count(message: Message, state: FSMContext):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Отменено.", reply_markup=main_menu_keyboard())
        return

    try:
        count = int(message.text.strip())
        if count < 1 or count > 100:
            raise ValueError()
    except ValueError:
        await message.answer(
            "❌ Введите корректное число от 1 до 100."
        )
        return

    data = await state.get_data()
    await state.update_data(product_count=count)
    await state.set_state(ManualStates.confirming)

    await message.answer(
        f"📋 *Проверьте данные покупки:*\n\n"
        f"🧾 Номер чека: `{data['receipt_number']}`\n"
        f"🏪 Магазин: {data['store_name']}\n"
        f"📦 Товаров Delato5: *{count} шт.*\n"
        f"🎟️ Будет начислено шансов: *{count}*\n\n"
        "⚠️ _Покупка будет проверена администратором_\n\n"
        "Всё верно?",
        parse_mode="Markdown",
        reply_markup=confirm_purchase_keyboard(0)
    )


@router.callback_query(ManualStates.confirming, F.data.startswith("confirm_purchase:"))
async def confirm_manual_purchase(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    purchase_id = await add_purchase(
        telegram_id=callback.from_user.id,
        receipt_number=data.get("receipt_number"),
        store_name=data.get("store_name"),
        product_count=data.get("product_count", 1),
        verified=False,  # Manual entries need admin approval
        verification_method="manual"
    )

    if purchase_id:
        total_chances = await get_user_chances(callback.from_user.id)
        await callback.message.edit_text(
            f"✅ *Покупка отправлена на проверку!*\n\n"
            f"⏳ Администратор проверит чек и начислит *{data.get('product_count', 1)}* шансов.\n"
            f"🎟️ Текущих шансов: *{total_chances}*\n\n"
            "Вы получите уведомление после проверки.",
            parse_mode="Markdown"
        )
    else:
        await callback.message.edit_text("❌ Ошибка. Попробуйте позже.")

    await callback.message.answer("Выберите действие:", reply_markup=main_menu_keyboard())
    await callback.answer()
