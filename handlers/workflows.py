import json

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, CommandHandler, CallbackQueryHandler,
    ConversationHandler, MessageHandler, filters
)

from database import (
    create_workflow, get_user_workflows,
    get_user_workflow, delete_workflow,
    set_workflow_enabled, get_user_history
)
from engine import run_user_workflow, validate_definition
from scheduler import FlowScheduler

NAME, MODE, INTERVAL, MESSAGE = range(4)

def get_scheduler(context):
    return context.application.bot_data["scheduler"]

async def new_command(update, context):
    await update.message.reply_text("Otomasyonun adını yaz:")
    return NAME

async def got_name(update, context):
    name = update.message.text.strip()

    if not name or len(name) > 60:
        await update.message.reply_text("İsim 1-60 karakter olmalı.")
        return NAME

    context.user_data["flow_name"] = name

    keyboard = [
        [InlineKeyboardButton("Zamanlanmış", callback_data="mode:interval")],
        [InlineKeyboardButton("Elle çalıştır", callback_data="mode:manual")]
    ]

    await update.message.reply_text(
        "Çalışma türünü seç:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return MODE

async def got_mode(update, context):
    query = update.callback_query
    await query.answer()

    mode = query.data.split(":")[1]
    context.user_data["flow_mode"] = mode

    if mode == "interval":
        await query.message.reply_text(
            "Kaç saniyede bir çalışsın? (60-2592000)"
        )
        return INTERVAL

    await query.message.reply_text("Gönderilecek Telegram mesajını yaz:")
    return MESSAGE

async def got_interval(update, context):
    try:
        seconds = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("Bir sayı gir.")
        return INTERVAL

    if not 60 <= seconds <= 2592000:
        await update.message.reply_text("60 ile 2592000 arasında olmalı.")
        return INTERVAL

    context.user_data["flow_seconds"] = seconds

    await update.message.reply_text("Gönderilecek Telegram mesajını yaz:")
    return MESSAGE

async def got_message(update, context):
    message = update.message.text.strip()

    if not message or len(message) > 4000:
        await update.message.reply_text("Mesaj 1-4000 karakter olmalı.")
        return MESSAGE

    mode = context.user_data["flow_mode"]

    trigger = {"type": mode}

    if mode == "interval":
        trigger["seconds"] = context.user_data["flow_seconds"]

    definition = {
        "trigger": trigger,
        "actions": [
            {"type": "telegram", "message": message}
        ]
    }

    try:
        validate_definition(definition)

        workflow_id = create_workflow(
            update.effective_user.id,
            context.user_data["flow_name"],
            definition
        )

        get_scheduler(context).reload()

    except Exception as exc:
        await update.message.reply_text(f"Hata: {exc}")
        return ConversationHandler.END

    await update.message.reply_text(
        f"✅ Otomasyon oluşturuldu. ID: {workflow_id}"
    )

    return ConversationHandler.END

async def cancel(update, context):
    await update.message.reply_text("İşlem iptal edildi.")
    return ConversationHandler.END

async def list_command(update, context):
    rows = get_user_workflows(update.effective_user.id)

    if not rows:
        await update.message.reply_text("Henüz otomasyonun yok.")
        return

    for row in rows:
        status = "Aktif" if row["enabled"] else "Pasif"

        keyboard = [[
            InlineKeyboardButton(
                "Çalıştır",
                callback_data=f"wf:run:{row['id']}"
            ),
            InlineKeyboardButton(
                "Aç/Kapat",
                callback_data=f"wf:toggle:{row['id']}"
            ),
            InlineKeyboardButton(
                "Sil",
                callback_data=f"wf:delete:{row['id']}"
            )
        ]]

        await update.message.reply_text(
            f"⚙️ {row['name']}\nID: {row['id']}\nDurum: {status}",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

async def history_command(update, context):
    rows = get_user_history(update.effective_user.id)

    if not rows:
        await update.message.reply_text("Çalışma geçmişi bulunamadı.")
        return

    lines = []

    for row in rows:
        lines.append(
            f"#{row['id']} | {row['workflow_name'] or 'Silinmiş'} | {row['status']}"
        )

    await update.message.reply_text("\n".join(lines))

async def workflow_callback(update, context):
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    action = parts[1]
    workflow_id = int(parts[2])
    user_id = query.from_user.id

    workflow = get_user_workflow(workflow_id, user_id)

    if not workflow:
        await query.message.reply_text("Otomasyon bulunamadı.")
        return

    if action == "run":
        try:
            await run_user_workflow(
                context.bot, workflow_id, user_id
            )
            await query.message.reply_text("✅ Çalıştırıldı.")
        except Exception as exc:
            await query.message.reply_text(f"❌ Hata: {exc}")

    elif action == "toggle":
        set_workflow_enabled(
            workflow_id,
            user_id,
            not bool(workflow["enabled"])
        )
        get_scheduler(context).reload()
        await query.message.reply_text("Durum güncellendi.")

    elif action == "delete":
        delete_workflow(workflow_id, user_id)
        get_scheduler(context).reload()
        await query.message.reply_text("Otomasyon silindi.")

async def export_command(update, context):
    rows = get_user_workflows(update.effective_user.id)

    data = [
        {
            "name": row["name"],
            "enabled": bool(row["enabled"]),
            "definition": json.loads(row["definition"])
        }
        for row in rows
    ]

    content = json.dumps(data, ensure_ascii=False, indent=2)

    from io import BytesIO
    file = BytesIO(content.encode("utf-8"))
    file.name = "flow-export.json"

    await update.message.reply_document(
        document=file,
        filename="flow-export.json"
    )

async def import_command(update, context):
    await update.message.reply_text(
        "JSON dosyasını belge olarak gönder. "
        "İçe aktarma özelliği bu ilk sürümde henüz etkin değil."
    )

def build_workflow_handlers():
    conversation = ConversationHandler(
        entry_points=[CommandHandler("new", new_command)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_name)],
            MODE: [CallbackQueryHandler(got_mode, pattern=r"^mode:")],
            INTERVAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_interval)],
            MESSAGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, got_message)]
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )

    return [
        conversation,
        CommandHandler("workflows", list_command),
        CommandHandler("history", history_command),
        CommandHandler("export", export_command),
        CommandHandler("import", import_command),
        CallbackQueryHandler(workflow_callback, pattern=r"^wf:(run|toggle|delete):")
    ]
