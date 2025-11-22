from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, filters,
    ContextTypes, ConversationHandler
)
import requests
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

ADMIN_ID = 342186794
NAME, PHONE, LINK, PRICE, SIZE, QUANTITY, USERNAME = range(7)

# Подключение к Google Таблице
def connect_sheet():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_file("credentials.json", scopes=scopes)
    client = gspread.authorize(creds)
    return client.open("PoizonOrders").sheet1

# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = """
👋 Добро пожаловать в Poizon Diller — ваш личный помощник для оформления заказов на одежду и обувь с платформы Poizon!

Чтобы сделать заказ, просто нажмите "Заказать" и следуйте подсказкам.
"""
    keyboard = [['Узнать курс', 'Заказать'], ['Инструкция']]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text(welcome_text, reply_markup=reply_markup)

# Получение курса
async def get_rate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        response = requests.get('https://www.cbr-xml-daily.ru/daily_json.js')
        data = response.json()
        yuan = data['Valute']['CNY']['Value']
        rate = yuan + 2
        await update.message.reply_text(f"📈 Курс конвертации юаня: {rate:.2f} руб.")
    except Exception:
        await update.message.reply_text("Не удалось получить курс. Попробуйте позже.")

# Кнопка "Инструкция"
async def send_instruction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("📘 Инструкция по регистрации в Poizon:\nhttps://telegra.ph/Kak-zaregistrirovatsya-v-POIZON-05-09")

# Начало заказа
async def order_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Введите ваше имя:")
    return NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['name'] = update.message.text
    await update.message.reply_text("Введите номер телефона (+7XXXXXXXXXX):")
    return PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip()
    if not phone.startswith("+7") or not phone[1:].isdigit() or len(phone) != 12:
        await update.message.reply_text("⚠️ Неверный формат. Введите номер в формате +7XXXXXXXXXX")
        return PHONE
    context.user_data['phone'] = phone
    await update.message.reply_text("Введите ссылку на товар:")
    return LINK

async def get_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['link'] = update.message.text
    await update.message.reply_text("Введите стоимость в юанях:")
    return PRICE

async def get_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['price'] = update.message.text
    await update.message.reply_text("Введите размер:")
    return SIZE

async def get_size(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['size'] = update.message.text
    await update.message.reply_text("Введите количество:")
    return QUANTITY

async def get_quantity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['quantity'] = update.message.text
    user = update.message.from_user

    if user.username:
        context.user_data['username'] = f"https://t.me/{user.username}"
        return await finalize_order(update, context)
    else:
        await update.message.reply_text(
            "📎 У вас не установлен username в Telegram.\n"
            "Пожалуйста, введите ваш Telegram-никнейм (например: @example):"
        )
        return USERNAME

async def get_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.message.text.strip()
    if not username.startswith("@"):
        await update.message.reply_text("⚠️ Введите username, начиная с @.")
        return USERNAME
    context.user_data['username'] = username
    return await finalize_order(update, context)

# Завершение заказа
async def finalize_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    name = context.user_data['name']
    phone = context.user_data['phone']
    link = context.user_data['link']
    price = context.user_data['price']
    size = context.user_data['size']
    quantity = context.user_data['quantity']
    client_link = context.user_data['username']

    order_text = f"""
📦 Новый заказ

👤 Имя: {name}
📱 Телефон: {phone}
🔗 Ссылка на товар: {link}
💰 Стоимость (юань): {price}
📏 Размер: {size}
🔢 Количество: {quantity}
🧾 Telegram: {client_link}
🕒 Время: {timestamp}
"""

    await context.bot.send_message(chat_id=ADMIN_ID, text=order_text)

    sheet = connect_sheet()
    sheet.append_row([name, phone, link, size, quantity, price, client_link, timestamp])

    await update.message.reply_text("✅ Спасибо! Ваш заказ принят. Мы скоро с вами свяжемся.")
    return ConversationHandler.END

# Отмена
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Оформление заказа отменено.")
    return ConversationHandler.END

# Запуск
def main():
    app = ApplicationBuilder().token("7555570787:AAFvH6hhbWDuxJCrAUkQf5nxW-amL3Kfxyw").build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", send_instruction))
    app.add_handler(MessageHandler(filters.Regex("Узнать курс"), get_rate))
    app.add_handler(MessageHandler(filters.Regex("Инструкция"), send_instruction))

    conv = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("Заказать"), order_start)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_link)],
            PRICE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_price)],
            SIZE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_size)],
            QUANTITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_quantity)],
            USERNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_username)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    app.add_handler(conv)

    app.run_polling()

if __name__ == '__main__':
    main()