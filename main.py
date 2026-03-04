import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Dict

from aiogram import Bot, Dispatcher, F, Router, BaseMiddleware
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, Update
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiocryptopay import CryptoPay

# ==========================================
# ⚙️ КОНФИГУРАЦИЯ И ТАРИФЫ
# ==========================================
API_TOKEN = "8618621939:AAG28pgbfqkgAtGQZM_j3j-hVSe6y_aylII"
CRYPTO_TOKEN = "543440:AA2iIvfJmwz4uItJXMcQo4NZUi7kgdQpang"

# Настройки тарифов (Цена за 1 день в $)
TIERS = {
    "Pro": {"price": 1.0, "desc": "💻 Код + Безлимитный текст"},
    "Elite": {"price": 2.5, "desc": "🖼 Аватарки + Код + Текст"},
    "Luxe": {"price": 5.0, "desc": "🎬 Видео + Все функции"}
}

# ==========================================
# 📊 БАЗА ДАННЫХ (Имитация)
# В продакшене замени на PostgreSQL + SQLAlchemy
# ==========================================
users_db = {}

def get_user_data(user_id: int):
    if user_id not in users_db:
        users_db[user_id] = {
            "tier": "Free",
            "expires": None,
            "requests_today": 0,
            "last_request_date": datetime.now().date()
        }
    return users_db[user_id]

# ==========================================
# 🧠 МАШИНА СОСТОЯНИЙ (FSM)
# ==========================================
class AIService(StatesGroup):
    choosing_mode = State()
    writing_code = State()
    making_avatar = State()
    making_video = State()

# ==========================================
# 🛡 MIDDLEWARE ДЛЯ ПРОВЕРКИ ЛИМИТОВ
# ==========================================
class AccessMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Update, Dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: Dict[str, Any]
    ) -> Any:
        # Пропускаем команды оплаты и старта без проверки
        if isinstance(event, Message) and event.text and (event.text.startswith('/start') or event.text.startswith('/pay')):
            return await handler(event, data)

        user = get_user_data(event.from_user.id)
        
        # Сброс лимитов каждые сутки
        if user["last_request_date"] < datetime.now().date():
            user["requests_today"] = 0
            user["last_request_date"] = datetime.now().date()

        # Проверка истечения подписки
        if user["tier"] != "Free" and user["expires"] < datetime.now():
            user["tier"] = "Free"
            user["expires"] = None
            await event.answer("⚠️ Ваша подписка истекла. Вы переведены на Free тариф.")

        # Логика лимитов для Free
        if user["tier"] == "Free" and user["requests_today"] >= 3:
            await event.answer("❌ Лимит 3/3 запроса исчерпан! Обновите тариф до Pro/Elite/Luxe.")
            return

        return await handler(event, data)

# ==========================================
# ⌨️ КЛАВИАТУРЫ (ДИЗАЙН)
# ==========================================
def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚡️ Начать работу", callback_data="start_ai")],
        [InlineKeyboardButton(text="💎 Пополнить баланс / Тарифы", callback_data="billing")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile")]
    ])

def ai_modes_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📝 Написать Код", callback_data="mode_code")],
        [InlineKeyboardButton(text="🎨 Сделать Аву", callback_data="mode_avatar")],
        [InlineKeyboardButton(text="📹 Сделать Видео", callback_data="mode_video")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="to_main")]
    ])

def billing_kb():
    btns = []
    for name, info in TIERS.items():
        btns.append([InlineKeyboardButton(text=f"{name} — {info['price']}$/день", callback_data=f"buy_{name}")])
    btns.append([InlineKeyboardButton(text="◀️ Назад", callback_data="to_main")])
    return InlineKeyboardMarkup(inline_keyboard=btns)

def duration_kb(tier):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 день", callback_data=f"checkout_{tier}_1")],
        [InlineKeyboardButton(text="7 дней", callback_data=f"checkout_{tier}_7")],
        [InlineKeyboardButton(text="30 дней", callback_data=f"checkout_{tier}_30")],
        [InlineKeyboardButton(text="◀️ Отмена", callback_data="billing")]
    ])

# ==========================================
# 🚀 ОБРАБОТЧИКИ
# ==========================================
router = Router()
crypto = CryptoPay(token=CRYPTO_TOKEN, testnet=True) # Смени на False для реала

@router.message(CommandStart())
async def cmd_start(message: Message):
    get_user_data(message.from_user.id)
    await message.answer(
        f"🦾 **Read | AI Bot** запущен!\n\n"
        "Я — твой персональный супер-компьютер. Генерирую код любой сложности, "
        "создаю уникальные аватары и видео по твоему запросу.\n\n"
        "📍 На тариф **Free** доступно 3 запроса в сутки.",
        reply_markup=main_kb(),
        parse_mode="Markdown"
    )

@router.callback_query(F.data == "to_main")
async def to_main(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("Главное меню **Read | AI Bot**:", reply_markup=main_kb(), parse_mode="Markdown")

@router.callback_query(F.data == "profile")
async def show_profile(call: CallbackQuery):
    u = get_user_data(call.from_user.id)
    exp_str = u['expires'].strftime("%d.%m.%Y %H:%M") if u['expires'] else "Infinity"
    text = (
        f"👤 **Ваш профиль:**\n\n"
        f"🏷 Тариф: `{u['tier']}`\n"
        f"📅 До: `{exp_str}`\n"
        f"🔋 Запросы сегодня: `{u['requests_today']}/3` (для Free)"
    )
    await call.message.edit_text(text, reply_markup=main_kb(), parse_mode="Markdown")

# --- ЛОГИКА ОПЛАТЫ ---

@router.callback_query(F.data == "billing")
async def show_billing(call: CallbackQuery):
    await call.message.edit_text("💎 **Выберите уровень подписки:**\n\n_Оплата принимается через CryptoBot (USDT/BTC/TON)_", 
                               reply_markup=billing_kb(), parse_mode="Markdown")

@router.callback_query(F.data.startswith("buy_"))
async def choose_duration(call: CallbackQuery):
    tier = call.data.split("_")[1]
    await call.message.edit_text(f"💳 Вы выбрали тариф **{tier}**.\nНа какой срок оформляем?", 
                               reply_markup=duration_kb(tier), parse_mode="Markdown")

@router.callback_query(F.data.startswith("checkout_"))
async def create_invoice(call: CallbackQuery):
    _, tier, days = call.data.split("_")
    total_price = TIERS[tier]["price"] * int(days)
    
    # Создаем инвойс
    invoice = await crypto.create_invoice(asset='USDT', amount=total_price)
    
    pay_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💸 Оплатить", url=invoice.pay_url)],
        [InlineKeyboardButton(text="🔄 Проверить статус", callback_data=f"verify_{invoice.invoice_id}_{tier}_{days}")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="billing")]
    ])
    
    await call.message.edit_text(
        f"🧾 **Счёт №{invoice.invoice_id}**\n\n"
        f"Товар: `Подписка {tier} на {days} дн.`\n"
        f"Сумма: **{total_price}$**",
        reply_markup=pay_kb,
        parse_mode="Markdown"
    )

@router.callback_query(F.data.startswith("verify_"))
async def verify_payment(call: CallbackQuery):
    _, inv_id, tier, days = call.data.split("_")
    invoices = await crypto.get_invoices(invoice_ids=inv_id)
    
    if invoices and invoices.status == 'paid':
        u = get_user_data(call.from_user.id)
        u["tier"] = tier
        now = datetime.now()
        if u["expires"] and u["expires"] > now:
            u["expires"] += timedelta(days=int(days))
        else:
            u["expires"] = now + timedelta(days=int(days))
            
        await call.message.edit_text(f"✅ **Оплата подтверждена!**\nВаш статус обновлен до **{tier}**.", 
                                   reply_markup=main_kb(), parse_mode="Markdown")
    else:
        await call.answer("⏳ Оплата еще не поступила...", show_alert=True)

# --- ЛОГИКА ГЕНЕРАЦИИ (FSM) ---

@router.callback_query(F.data == "start_ai")
async def choose_ai_mode(call: CallbackQuery):
    await call.message.edit_text("🚀 **Выберите режим ИИ:**", reply_markup=ai_modes_kb(), parse_mode="Markdown")

@router.callback_query(F.data.startswith("mode_"))
async def set_ai_state(call: CallbackQuery, state: FSMContext):
    mode = call.data.split("_")[1]
    u = get_user_data(call.from_user.id)
    
    # Простая проверка прав доступа к режимам
    if mode == "avatar" and u["tier"] == "Free":
        return await call.answer("❌ Режим Аватарок доступен с Elite!", show_alert=True)
    if mode == "video" and u["tier"] not in ["Luxe"]:
        return await call.answer("❌ Режим Видео доступен только в Luxe!", show_alert=True)

    await state.update_data(current_mode=mode)
    if mode == "code":
        await state.set_state(AIService.writing_code)
        msg = "💻 Опишите задачу для кода:"
    elif mode == "avatar":
        await state.set_state(AIService.making_avatar)
        msg = "🎨 Опишите, какую аватарку вы хотите:"
    else:
        await state.set_state(AIService.making_video)
        msg = "📹 Опишите сценарий для видео:"

    await call.message.edit_text(msg + "\n\n_(Используйте максимально подробное описание)_", 
                               reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="to_main")]]))

@router.message(AIService.writing_code)
@router.message(AIService.making_avatar)
@router.message(AIService.making_video)
async def process_ai_request(message: Message, state: FSMContext):
    user = get_user_data(message.from_user.id)
    data = await state.get_data()
    mode = data.get("current_mode")
    
    processing_msg = await message.answer(f"⏳ **Read AI** генерирует ваш {mode}... Пожалуйста, подождите.")
    
    # Имитация работы API (OpenAI/Replicate)
    await asyncio.sleep(4)
    
    if user["tier"] == "Free":
        user["requests_today"] += 1
        
    await processing_msg.delete()
    await message.answer(
        f"✅ **Ваш {mode} готов!**\n\n[РЕЗУЛЬТАТ ОТ НЕЙРОСЕТИ ТУТ]\n\nОсталось лимитов сегодня: {3 - user['requests_today'] if user['tier'] == 'Free' else '∞'}",
        reply_markup=main_kb(),
        parse_mode="Markdown"
    )
    await state.clear()

# ==========================================
# 🏁 ЗАПУСК
# ==========================================
async def main():
    bot = Bot(token=API_TOKEN)
    dp = Dispatcher()
    
    # Подключаем middleware
    dp.message.middleware(AccessMiddleware())
    
    dp.include_router(router)
    logging.basicConfig(level=logging.INFO)
    
    print(">>> Бот Read | AI Bot успешно запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.error("Бот остановлен!")
