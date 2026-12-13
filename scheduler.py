import json
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from database import get_all_workflows
from engine import execute_definition
from config import TIMEZONE

class FlowScheduler:
    def __init__(self, bot):
        self.bot = bot
        self.scheduler = AsyncIOScheduler(timezone=TIMEZONE)

    def start(self):
        self.scheduler.start()
        self.reload()

    def reload(self):
        if not self.scheduler.running:
            return

        self.scheduler.remove_all_jobs()

        for workflow in get_all_workflows():
            if not workflow["enabled"]:
                continue

            try:
                definition = json.loads(workflow["definition"])
                trigger = definition["trigger"]

                if trigger.get("type") != "interval":
                    continue

                seconds = trigger["seconds"]

                if not isinstance(seconds, int) or not 60 <= seconds <= 2592000:
                    continue

                self.scheduler.add_job(
                    execute_definition,
                    trigger="interval",
                    seconds=seconds,
                    args=[
                        self.bot,
                        workflow["id"],
                        workflow["user_id"],
                        definition
                    ],
                    id=f"workflow_{workflow['id']}",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True
                )
            except (ValueError, KeyError, TypeError):
                continue

    def shutdown(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
