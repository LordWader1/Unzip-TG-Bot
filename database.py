import motor.motor_asyncio
from datetime import datetime, timedelta
import pytz
import config

client = motor.motor_asyncio.AsyncIOMotorClient(config.MONGO_URI)
db = client[config.DATABASE_NAME]
users_col = db['users']

tz = pytz.timezone(config.TIMEZONE)

def get_today_str():
    return datetime.now(tz).strftime("%Y-%m-%d")

async def get_user(user_id: int):
    user = await users_col.find_one({"_id": user_id})
    if not user:
        user = {
            "_id": user_id,
            "registered_at": datetime.now(tz),
            "is_premium": False,
            "premium_expiry": None,
            "daily_count": 0,
            "last_reset": get_today_str(),
            "total_zips_processed": 0
        }
        await users_col.insert_one(user)
    return user

def _to_aware_tz(dt: datetime) -> datetime:
    """Convert a naive (UTC from MongoDB) or aware datetime to the configured timezone."""
    if dt.tzinfo is None:
        return pytz.utc.localize(dt).astimezone(tz)
    return dt.astimezone(tz)

async def _resolve_premium_status(user: dict) -> bool:
    """Return True if user has active non-expired premium, clearing expired state in DB."""
    is_premium = bool(user.get("is_premium", False))
    expiry = user.get("premium_expiry")
    if is_premium and expiry:
        if datetime.now(tz) > _to_aware_tz(expiry):
            is_premium = False
            await users_col.update_one(
                {"_id": user["_id"]},
                {"$set": {"is_premium": False, "premium_expiry": None}}
            )
    return is_premium

async def is_user_premium(user_id: int) -> bool:
    user = await get_user(user_id)
    return await _resolve_premium_status(user)

async def check_and_update_quota(user_id: int) -> bool:
    user = await get_user(user_id)
    today = get_today_str()
    
    # Reset quota if it's a new day
    if user.get("last_reset") != today:
        user["daily_count"] = 0
        user["last_reset"] = today
        await users_col.update_one({"_id": user_id}, {"$set": {"daily_count": 0, "last_reset": today}})
    
    is_premium = await _resolve_premium_status(user)

    if is_premium:
        if config.PREMIUM_DAILY_LIMIT == 0 or user["daily_count"] < config.PREMIUM_DAILY_LIMIT:
            await users_col.update_one({"_id": user_id}, {"$inc": {"daily_count": 1, "total_zips_processed": 1}})
            return True
        return False
    else:
        if user["daily_count"] < config.FREE_DAILY_LIMIT:
            await users_col.update_one({"_id": user_id}, {"$inc": {"daily_count": 1, "total_zips_processed": 1}})
            return True
        return False

async def make_premium(user_id: int, days: int):
    expiry = datetime.now(tz) + timedelta(days=days)
    await users_col.update_one(
        {"_id": user_id},
        {
            "$set": {"is_premium": True, "premium_expiry": expiry},
            "$setOnInsert": {
                "registered_at": datetime.now(tz),
                "daily_count": 0,
                "last_reset": get_today_str(),
                "total_zips_processed": 0,
            },
        },
        upsert=True
    )

async def remove_premium(user_id: int):
    await users_col.update_one(
        {"_id": user_id},
        {"$set": {"is_premium": False, "premium_expiry": None}}
    )

async def get_stats():
    total_users = await users_col.count_documents({})
    premium_users = await users_col.count_documents({"is_premium": True})
    return total_users, premium_users
