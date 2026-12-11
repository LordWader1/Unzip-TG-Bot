import math
from datetime import datetime, timedelta
import motor.motor_asyncio
import pytz
import config

client = motor.motor_asyncio.AsyncIOMotorClient(config.MONGO_URI)
db = client[config.DATABASE_NAME]
users_col = db["users"]
settings_col = db["settings"]
pending_deletes_col = db["pending_deletes"]

tz = pytz.timezone(config.TIMEZONE)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return pytz.UTC.localize(dt)
    return dt.astimezone(pytz.UTC)


def get_today_str() -> str:
    return datetime.now(tz).strftime("%Y-%m-%d")


def get_default_settings() -> dict:
    return {
        "_id": "bot_settings",
        "free_daily_limit": config.FREE_DAILY_LIMIT,  # -1 = Unlimited, 0 = Disabled, >0 = Daily limit
        "free_max_file_size_mb": config.MAX_FILE_SIZE_MB,  # 0 = Unlimited (Telegram max)
        "free_cooldown_seconds": config.FREE_COOLDOWN_SECONDS,  # 0 = No cooldown
        "force_sub_enabled": config.FORCE_SUB_ENABLED,
        "force_sub_channel": config.FORCE_SUB_CHANNEL,
        "force_sub_invite_link": config.FORCE_SUB_INVITE_LINK,
        "auto_delete_enabled": config.AUTO_DELETE_ENABLED,
        "auto_delete_time": config.AUTO_DELETE_TIME,  # seconds
        "premium_default_days": config.PREMIUM_DEFAULT_DAYS,
    }


async def get_settings() -> dict:
    defaults = get_default_settings()
    doc = await settings_col.find_one({"_id": "bot_settings"})
    if not doc:
        await settings_col.update_one(
            {"_id": "bot_settings"},
            {"$setOnInsert": defaults},
            upsert=True,
        )
        return await settings_col.find_one({"_id": "bot_settings"}) or defaults

    # Backfill any newly introduced setting keys
    missing = {k: v for k, v in defaults.items() if k not in doc}
    if missing:
        await settings_col.update_one({"_id": "bot_settings"}, {"$set": missing})
        doc.update(missing)
    return doc


async def update_settings(**kwargs) -> dict:
    await get_settings()
    await settings_col.update_one(
        {"_id": "bot_settings"},
        {"$set": kwargs},
        upsert=True,
    )
    return await get_settings()


async def get_user(user_id: int) -> dict:
    user = await users_col.find_one({"_id": user_id})
    today = get_today_str()
    if not user:
        new_user = {
            "_id": user_id,
            "registered_at": datetime.now(pytz.UTC),
            "is_premium": False,
            "premium_expiry": None,
            "daily_count": 0,
            "last_reset": today,
            "last_zip_at": None,
            "total_zips_processed": 0,
        }
        await users_col.update_one(
            {"_id": user_id},
            {"$setOnInsert": new_user},
            upsert=True,
        )
        return await users_col.find_one({"_id": user_id}) or new_user

    updates = {}
    if user.get("last_reset") != today:
        user["daily_count"] = 0
        user["last_reset"] = today
        updates["daily_count"] = 0
        updates["last_reset"] = today

    if user.get("is_premium") and user.get("premium_expiry"):
        if datetime.now(pytz.UTC) > _as_utc(user["premium_expiry"]):
            user["is_premium"] = False
            user["premium_expiry"] = None
            updates["is_premium"] = False
            updates["premium_expiry"] = None

    if updates:
        await users_col.update_one({"_id": user_id}, {"$set": updates})

    return user


async def check_user_access(user_id: int) -> tuple[bool, str | None, dict]:
    """Check if user can process a ZIP right now and consume quota if allowed."""
    user = await get_user(user_id)
    settings = await get_settings()

    if user.get("is_premium"):
        prem_limit = config.PREMIUM_DAILY_LIMIT
        if prem_limit == 0 or user.get("daily_count", 0) < prem_limit:
            now_utc = datetime.now(pytz.UTC)
            await users_col.update_one(
                {"_id": user_id},
                {
                    "$inc": {"daily_count": 1, "total_zips_processed": 1},
                    "$set": {"last_zip_at": now_utc},
                },
            )
            return True, None, {"user": user, "settings": settings}
        return False, "premium_limit", {"limit": prem_limit}

    # Free user checks
    free_limit = settings.get("free_daily_limit", config.FREE_DAILY_LIMIT)
    if free_limit == 0:
        return False, "free_disabled", {"limit": 0}
    if free_limit > 0 and user.get("daily_count", 0) >= free_limit:
        return False, "free_limit", {"limit": free_limit, "used": user.get("daily_count", 0)}

    cooldown = settings.get("free_cooldown_seconds", 0)
    last_zip_at = user.get("last_zip_at")
    if cooldown > 0 and last_zip_at:
        elapsed = (datetime.now(pytz.UTC) - _as_utc(last_zip_at)).total_seconds()
        if elapsed < cooldown:
            remaining = math.ceil(cooldown - elapsed)
            return False, "cooldown", {"remaining": remaining, "cooldown": cooldown}

    now_utc = datetime.now(pytz.UTC)
    await users_col.update_one(
        {"_id": user_id},
        {
            "$inc": {"daily_count": 1, "total_zips_processed": 1},
            "$set": {"last_zip_at": now_utc},
        },
    )
    return True, None, {"user": user, "settings": settings}


async def check_and_update_quota(user_id: int) -> bool:
    allowed, _, _ = await check_user_access(user_id)
    return allowed


async def make_premium(user_id: int, days: int):
    await get_user(user_id)
    expiry = datetime.now(pytz.UTC) + timedelta(days=days)
    await users_col.update_one(
        {"_id": user_id},
        {"$set": {"is_premium": True, "premium_expiry": expiry}},
        upsert=True,
    )


async def remove_premium(user_id: int):
    await users_col.update_one(
        {"_id": user_id},
        {"$set": {"is_premium": False, "premium_expiry": None}},
    )


async def reset_all_free_quotas() -> int:
    result = await users_col.update_many(
        {"is_premium": {"$ne": True}},
        {"$set": {"daily_count": 0, "last_zip_at": None}},
    )
    return result.modified_count


async def get_stats() -> dict:
    now_utc = datetime.now(pytz.UTC)
    total_users = await users_col.count_documents({})
    premium_users = await users_col.count_documents({
        "is_premium": True,
        "$or": [
            {"premium_expiry": None},
            {"premium_expiry": {"$gt": now_utc}},
        ],
    })
    agg = await users_col.aggregate([
        {"$group": {"_id": None, "total_zips": {"$sum": "$total_zips_processed"}}}
    ]).to_list(length=1)
    total_zips = agg[0]["total_zips"] if agg else 0
    return {
        "total_users": total_users,
        "premium_users": premium_users,
        "free_users": max(0, total_users - premium_users),
        "total_zips": total_zips,
    }


async def add_pending_delete(
    chat_id: int,
    message_ids: list[int],
    status_message_id: int | None,
    delete_at: datetime,
    delay_seconds: int,
):
    doc = {
        "chat_id": chat_id,
        "message_ids": message_ids,
        "status_message_id": status_message_id,
        "delete_at": delete_at,
        "delay_seconds": delay_seconds,
        "created_at": datetime.now(pytz.UTC),
    }
    res = await pending_deletes_col.insert_one(doc)
    return res.inserted_id


async def get_pending_deletes() -> list[dict]:
    return await pending_deletes_col.find({}).to_list(length=None)


async def remove_pending_delete(doc_id):
    await pending_deletes_col.delete_one({"_id": doc_id})
