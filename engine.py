import asyncio
import json
from database import (
    create_run, finish_run, get_workflow
)
from config import MAX_CONCURRENT_RUNS

semaphore = asyncio.Semaphore(MAX_CONCURRENT_RUNS)

def validate_definition(data):
    if not isinstance(data, dict):
        raise ValueError("Otomasyon JSON nesnesi olmalı.")

    trigger = data.get("trigger")
    actions = data.get("actions")

    if not isinstance(trigger, dict):
        raise ValueError("Geçerli bir trigger gerekli.")

    if trigger.get("type") not in ("manual", "interval"):
        raise ValueError("Desteklenmeyen tetikleyici.")

    if not isinstance(actions, list) or not actions:
        raise ValueError("En az bir işlem gerekli.")

    for action in actions:
        if not isinstance(action, dict):
            raise ValueError("Geçersiz işlem.")

        if action.get("type") not in ("telegram", "log"):
            raise ValueError("Desteklenmeyen işlem türü.")

        if action["type"] == "telegram":
            message = action.get("message")
            if not isinstance(message, str) or not message.strip():
                raise ValueError("Telegram mesajı boş olamaz.")

    if trigger["type"] == "interval":
        interval = trigger.get("seconds")
        if not isinstance(interval, int) or not 60 <= interval <= 2592000:
            raise ValueError("Aralık 60 ile 2592000 saniye arasında olmalı.")

    return data

async def execute_definition(bot, workflow_id, user_id, definition):
    async with semaphore:
        run_id = create_run(workflow_id, user_id)

        try:
            data = validate_definition(definition)

            for action in data["actions"]:
                kind = action["type"]

                if kind == "telegram":
                    await bot.send_message(
                        chat_id=user_id,
                        text=action["message"]
                    )

                elif kind == "log":
                    print("[FLOW]", action.get("message", "Otomasyon çalıştı"))

            finish_run(run_id, "success", "İşlem tamamlandı.")

        except Exception as exc:
            finish_run(run_id, "error", str(exc))
            raise

async def run_user_workflow(bot, workflow_id, user_id):
    workflow = get_workflow(workflow_id)

    if not workflow or workflow["user_id"] != user_id:
        raise ValueError("Otomasyon bulunamadı.")

    definition = json.loads(workflow["definition"])

    if definition["trigger"]["type"] != "manual":
        raise ValueError("Bu otomasyon elle çalıştırılamaz.")

    await execute_definition(
        bot, workflow_id, user_id, definition
    )
