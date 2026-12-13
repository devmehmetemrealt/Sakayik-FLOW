import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

def get_int(name, default):
    try:
        return int(os.getenv(name, default))
    except (ValueError, TypeError):
        return default

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
DB_NAME = os.getenv("DB_NAME", "data/flow.db")
TIMEZONE = os.getenv("TIMEZONE", "Europe/Istanbul")

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

MAX_WORKFLOWS_PER_USER = get_int("MAX_WORKFLOWS_PER_USER", 20)
MAX_CONCURRENT_RUNS = get_int("MAX_CONCURRENT_RUNS", 5)

DB_PATH = BASE_DIR / DB_NAME
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

if not BOT_TOKEN or BOT_TOKEN == "TOKENINI_BURAYA_YAZ":
    raise RuntimeError("Önce .env dosyasına BOT_TOKEN gir.")
