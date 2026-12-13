from telegram import Update
from telegram.ext import ContextTypes
from config import ADMIN_IDS
from database import get_statistics, get_all_workflows

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    if user_id not in ADMIN_IDS:
        await update.message.reply_text("Bu komut için yetkin yok.")
        return

    stats = get_statistics()

    await update.message.reply_text(
        "⚙️ FLOW Yönetim Paneli\n\n"
        f"👥 Kullanıcı: {stats['users']}\n"
        f"📂 Otomasyon: {stats['workflows']}\n"
        f"🟢 Aktif: {stats['active_workflows']}\n"
        f"▶️ Çalıştırma: {stats['runs']}"
    )

async def all_workflows_command(update, context):
    if update.effective_user.id not in ADMIN_IDS:
        return

    rows = get_all_workflows()

    if not rows:
        await update.message.reply_text("Otomasyon bulunamadı.")
        return

    for row in rows[:30]:
        await update.message.reply_text(
            f"ID: {row['id']}\n"
            f"Kullanıcı: {row['user_id']}\n"
            f"İsim: {row['name']}\n"
            f"Aktif: {bool(row['enabled'])}"
        )
