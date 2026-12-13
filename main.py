import logging

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters
)

from config import BOT_TOKEN
from database import init_db, upsert_user
from scheduler import FlowScheduler
from handlers.start import start
from handlers.workflows import build_workflow_handlers
from handlers.admin import admin_command, all_workflows_command

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)

async def track_user(update, context):
    user = update.effective_user

    if user:
        upsert_user(
            user.id,
            user.username,
            user.first_name
        )

async def post_init(application):
    scheduler = FlowScheduler(application.bot)
    application.bot_data["scheduler"] = scheduler
    scheduler.start()

async def post_shutdown(application):
    scheduler = application.bot_data.get("scheduler")

    if scheduler:
        scheduler.shutdown()

def main():
    init_db()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    app.add_handler(CommandHandler("start", start), group=0)

    for handler in build_workflow_handlers():
        app.add_handler(handler, group=0)

    app.add_handler(CommandHandler("admin", admin_command), group=0)
    app.add_handler(
        CommandHandler("allworkflows", all_workflows_command),
        group=0
    )

    app.add_handler(
        MessageHandler(filters.ALL, track_user),
        group=10
    )

    print("FLOW başlatılıyor...")
    app.run_polling()

if __name__ == "__main__":
    main()
