import os
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.environ.get("API_ID", 0))
API_HASH = os.environ.get("API_HASH", "")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
MONGO_URI = os.environ.get("MONGO_URI", "")
DATABASE_NAME = os.environ.get("DATABASE_NAME", "zipextractor")

# Comma-separated admin IDs
ADMIN_IDS = [int(x.strip()) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip()]

MAX_FILE_SIZE_MB = int(os.environ.get("MAX_FILE_SIZE_MB", 2000))
FREE_DAILY_LIMIT = int(os.environ.get("FREE_DAILY_LIMIT", 3))
PREMIUM_DAILY_LIMIT = int(os.environ.get("PREMIUM_DAILY_LIMIT", 0)) # 0 = Unlimited
PREMIUM_DEFAULT_DAYS = int(os.environ.get("PREMIUM_DEFAULT_DAYS", 30))
TIMEZONE = os.environ.get("TIMEZONE", "Asia/Kolkata")
