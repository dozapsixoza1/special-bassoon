import asyncio
import logging
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart

# --- НАСТРОЙКИ ---
BOT_TOKEN = "8618621939:AAG28pgbfqkgAtGQZM_j3j-hVSe6y_aylII"

# Цены за 1 день в долларах (для примера)
PRICES = {
    "Pro": 1.0,
    "Elite": 2.5,
    "Luxe": 5.0
}

# --- БАЗА ДАННЫХ (Имитация) ---
# В реальном проекте используй SQLite или PostgreSQL (например, через SQLAlchemy или asyncpg)
users_db = {}

def get_or_create_user(user_id: int):
    if user_id not in users_db:
        users_db[user_id] = {
            "tier": "Free",
            "requests_today": 0,
            "sub_expires": None,
            "last_request_date": datetime.now().date()
        }
    return users_db[user_id]

# --- КЛАВИАТУРЫ ---
def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧠 Сгенерировать контент", callback_data="generate_menu")],
        [InlineKeyboardButton(text="💎 Купить подписку", callback_data="buy_sub")],
        [InlineKeyboardButton(text="👤 Мой профиль", callback_data="profile")]
    ])

def get_sub_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⭐ Pro (от {PRICES['Pro']}$/день)", callback_data="sub_Pro")],
        [InlineKeyboardButton(text=f"🔥 Elite (от {PRICES['Elite']}$/день)", callback_data="sub_Elite")],
        [InlineKeyboardButton(text=f"👑 Luxe (от {PRICES['Luxe']}$/день)", callback_data="sub_Luxe")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu")]
    ])

def get_duration_keyboard(tier: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 День", callback_data=f"pay_{tier}_1")],
        [InlineKeyboardButton(text="7 Дней", callback_data=f"pay_{tier}_7")],
        [InlineKeyboardButton(text="30 Дней", callback_data=f"pay_{tier}_30")],
        [InlineKeyboardButton(text="◀️ Назад к тарифам", callback_data="buy_sub")]
    ])

# --- РОУТЕР И ОБРАБОТЧИКИ ---
router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message):
    get_or_create_user(message.from_user.id)
    text = (
        f"Привет, {message.from_user.first_name}! 👋\n\n"
        "Я мощный ИИ-бот. Я умею писать код, создавать аватарки, видео и многое другое.\n"
        "У тебя тариф **Free** (3 запроса в день).\n\n"
        "Выбери действие ниже:"
    )
    await message.answer(text, reply_markup=get_main_keyboard())

@router.callback_query(F.data == "main_menu")
async def back_to_main(callback: CallbackQuery):
    await callback.message.edit_text("Главное меню:", reply_markup=get_main_keyboard())
    await callback.answer()

@router.callback_query(F.data == "profile")
async def show_profile(callback: CallbackQuery):
    user = get_or_create_user(callback.from_user.id)
    tier = user["tier"]
    reqs = user["requests_today"]
    
    text = f"👤 **Твой профиль:**\n\nТекущий тариф: **{tier}**\n"
    if tier == "Free":
        text += f"Использовано запросов сегодня: {reqs}/3\n"
    else:
        expires = user["sub_expires"].strftime("%Y-%m-%d %H:%M") if user["sub_expires"] else "Бессрочно?"
        text += f"Подписка активна до: {expires}\n"
        
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu")]
    ]))
    await callback.answer()

@router.callback_query(F.data == "buy_sub")
async def show_subscriptions(callback: CallbackQuery):
    await callback.message.edit_text("Выбери тарифный план:", reply_markup=get_sub_keyboard())
    await callback.answer()

@router.callback_query(F.data.startswith("sub_"))
async def choose_duration(callback: CallbackQuery):
    tier = callback.data.split("_")[1]
    text = f"Ты выбрал тариф **{tier}**.\nНа сколько дней хочешь приобрести подписку?"
    await callback.message.edit_text(text, reply_markup=get_duration_keyboard(tier))
    await callback.answer()

@router.callback_query(F.data.startswith("pay_"))
async def process_payment(callback: CallbackQuery):
    _, tier, days = callback.data.split("_")
    days = int(days)
    total_price = PRICES[tier] * days
    
    # ❗️ ЗДЕСЬ ДОЛЖЕН БЫТЬ КОД ВЫЗОВА CRYPTOBOT API ❗️
    # Например: invoice = await cryptopay.create_invoice(amount=total_price, asset="USDT")
    invoice_url = "https://t.me/CryptoBot?start=example_invoice" # Заглушка
    
    pay_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"Оплатить {total_price}$", url=invoice_url)],
        [InlineKeyboardButton(text="Проверить оплату", callback_data=f"checkpay_{tier}_{days}")],
        [InlineKeyboardButton(text="Отмена", callback_data="buy_sub")]
    ])
    
    await callback.message.edit_text(
        f"К оплате: **{total_price}$** за {days} дней тарифа **{tier}**.\nОплати по кнопке ниже и нажми 'Проверить оплату'.", 
        reply_markup=pay_kb
    )
    await callback.answer()

@router.callback_query(F.data.startswith("checkpay_"))
async def check_payment(callback: CallbackQuery):
    _, tier, days = callback.data.split("_")
    
    # ❗️ ЗДЕСЬ ДОЛЖЕН БЫТЬ КОД ПРОВЕРКИ СТАТУСА СЧЕТА CRYPTOBOT API ❗️
    # Имитируем успешную оплату для примера:
    payment_successful = True 
    
    if payment_successful:
        user = get_or_create_user(callback.from_user.id)
        user["tier"] = tier
        
        # Продлеваем подписку от текущего момента или прибавляем к оставшемуся времени
        if user["sub_expires"] and user["sub_expires"] > datetime.now():
            user["sub_expires"] += timedelta(days=int(days))
        else:
            user["sub_expires"] = datetime.now() + timedelta(days=int(days))
            
        await callback.message.edit_text(f"✅ Оплата прошла успешно! Теперь у тебя тариф **{tier}**.", reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="К генерации 🚀", callback_data="generate_menu")]
        ]))
    else:
        await callback.answer("Оплата пока не найдена. Попробуй через минуту.", show_alert=True)

@router.callback_query(F.data == "generate_menu")
async def generate_menu(callback: CallbackQuery):
    user = get_or_create_user(callback.from_user.id)
    
    # Обнуляем лимиты, если наступил новый день
    if user["last_request_date"] < datetime.now().date():
        user["requests_today"] = 0
        user["last_request_date"] = datetime.now().date()
        
    # Проверка лимитов для Free
    if user["tier"] == "Free" and user["requests_today"] >= 3:
        await callback.message.edit_text(
            "🛑 Лимит исчерпан! На тарифе Free доступно только 3 запроса в день.\n"
            "Приобрети подписку, чтобы продолжить без ограничений.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="💎 Купить подписку", callback_data="buy_sub")],
                [InlineKeyboardButton(text="◀️ В главное меню", callback_data="main_menu")]
            ])
        )
        return

    # Проверка истечения подписки
    if user["tier"] != "Free":
        if user["sub_expires"] < datetime.now():
            user["tier"] = "Free"
            await callback.answer("Твоя подписка истекла! Ты переведен на тариф Free.", show_alert=True)
            return
            
    # Если проверки пройдены, засчитываем запрос (если Free)
    if user["tier"] == "Free":
        user["requests_today"] += 1
        
    # ❗️ ЗДЕСЬ ДОЛЖЕН БЫТЬ ВЫЗОВ ИИ (OpenAI, Midjourney и т.д.) ❗️
    await callback.message.edit_text(
        "🧠 (Здесь бот спрашивает промпт и генерирует код, картинку или видео с помощью API ИИ...)",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Назад", callback_data="main_menu")]
        ])
    )

# --- ЗАПУСК БОТА ---
async def main():
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    
    print("Бот запущен!")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
