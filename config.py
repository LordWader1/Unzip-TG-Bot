import os
from dotenv import load_dotenv

load_dotenv()


def _get_bool(key: str, default: bool = False) -> bool:
    val = os.environ.get(key)
    if val is None or val == "":
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _get_int(key: str, default: int) -> int:
    val = os.environ.get(key)
    if val is None or val.strip() == "":
        return default
    return int(val)


API_ID = _get_int("API_ID", 0)
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
MONGO_URI = os.environ.get("MONGO_URI", "")
DATABASE_NAME = os.environ.get("DATABASE_NAME", "zipextractor")

# Comma-separated admin IDs
ADMIN_IDS = [int(x.strip()) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip().isdigit()]

MAX_FILE_SIZE_MB = _get_int("MAX_FILE_SIZE_MB", 2000)
FREE_DAILY_LIMIT = _get_int("FREE_DAILY_LIMIT", 3)
FREE_COOLDOWN_SECONDS = _get_int("FREE_COOLDOWN_SECONDS", 0)
PREMIUM_DAILY_LIMIT = _get_int("PREMIUM_DAILY_LIMIT", 0)  # 0 = Unlimited
PREMIUM_DEFAULT_DAYS = _get_int("PREMIUM_DEFAULT_DAYS", 30)
TIMEZONE = os.environ.get("TIMEZONE", "Asia/Kolkata")

# Force Subscribe Defaults (can be managed dynamically via Admin Panel)
FORCE_SUB_ENABLED = _get_bool("FORCE_SUB_ENABLED", False)
FORCE_SUB_CHANNEL = os.environ.get("FORCE_SUB_CHANNEL", "").strip() or None
FORCE_SUB_INVITE_LINK = os.environ.get("FORCE_SUB_INVITE_LINK", "").strip() or None

# Auto-Delete Files Defaults (can be managed dynamically via Admin Panel)
AUTO_DELETE_ENABLED = _get_bool("AUTO_DELETE_ENABLED", False)
AUTO_DELETE_TIME = _get_int("AUTO_DELETE_TIME", 300)  # Default 5 minutes (in seconds)
