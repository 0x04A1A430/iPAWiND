import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0") or 0)
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")
BOT_API_BASE_URL = os.getenv("BOT_API_BASE_URL", "http://api:8081")
PUBLIC_DOMAIN = os.getenv("PUBLIC_DOMAIN", "https://sign.lastly.asia").rstrip("/")

WEB_ROOT = Path(os.getenv("WEB_ROOT", "/app/web"))
DATA_DIR = Path(os.getenv("DATA_DIR", "/app/data"))
REDIS_URL = os.getenv("REDIS_URL", "redis://db:6379/0")

ADMIN_IDS = {
    int(x)
    for x in os.getenv("ADMIN_IDS", "").split(",")
    if x.strip()
}
MAX_IPA_SIZE = int(os.getenv("MAX_IPA_SIZE", "324288000") or 324288000)
SIGN_MIN_SECONDS = float(os.getenv("SIGN_MIN_SECONDS", "15") or 15)

DOWNLOAD_DIR = DATA_DIR / "uploads"
CERTS_DIR = DATA_DIR / "certs"
