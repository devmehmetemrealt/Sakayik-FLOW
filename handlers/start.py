from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import upsert_user

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    upsert_user(user.id, user.username, user.first_name)

    keyboard = [
        [InlineKeyboardButton("➕ Otomasyon oluştur", callback_data="new")],
        [InlineKeyboardButton("📂 Otomasyonlarım", callback_data="list")],
        [InlineKeyboardButton("📜 Geçmiş", callback_data="history")],
    ]

    await update.message.reply_text(
        "⚡ FLOW otomasyon platformuna hoş geldin.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
