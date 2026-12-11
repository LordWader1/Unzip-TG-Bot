import asyncio
from pyrogram import Client, filters
from pyrogram.errors import FloodWait, MessageNotModified
from pyrogram.types import CallbackQuery, Message
import config
import database
from keyboards.menus import (
    admin_autodelete_menu,
    admin_cancel_menu,
    admin_cooldown_menu,
    admin_free_limit_menu,
    admin_free_maxsize_menu,
    admin_fsub_menu,
    admin_menu,
    admin_premium_menu,
    admin_time_limits_menu,
)
from utils.force_sub import verify_channel_setup
from utils.helpers import format_duration, format_free_limit, parse_duration

# Stores active multi-step input state per admin user ID
ADMIN_STATES: dict[int, str] = {}


def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


async def _safe_edit(message: Message, text: str, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except MessageNotModified:
        pass


async def _render_admin_home_text() -> str:
    settings = await database.get_settings()
    fsub_status = (
        f"✅ Enabled (`{settings['force_sub_channel']}`)"
        if settings.get("force_sub_enabled") and settings.get("force_sub_channel")
        else "❌ Disabled"
    )
    ad_status = (
        f"✅ Enabled ({format_duration(settings.get('auto_delete_time', 300))})"
        if settings.get("auto_delete_enabled")
        else "❌ Disabled"
    )
    cooldown = format_duration(settings.get("free_cooldown_seconds", 0))
    free_limit = format_free_limit(settings.get("free_daily_limit", config.FREE_DAILY_LIMIT))

    return (
        "👑 **Admin Panel**\n\n"
        f"**Free Daily Limit:** {free_limit}\n"
        f"**Free Max File Size:** {settings.get('free_max_file_size_mb', config.MAX_FILE_SIZE_MB)} MB\n"
        f"**Free Cooldown:** {cooldown}\n"
        f"**Force Subscribe:** {fsub_status}\n"
        f"**Auto-Delete Files:** {ad_status}\n"
        f"**Default Premium Days:** {settings.get('premium_default_days', config.PREMIUM_DEFAULT_DAYS)} days"
    )


async def _render_free_limit_text(settings: dict) -> str:
    free_limit = format_free_limit(settings.get("free_daily_limit", config.FREE_DAILY_LIMIT))
    max_size = settings.get("free_max_file_size_mb", config.MAX_FILE_SIZE_MB)
    cooldown = format_duration(settings.get("free_cooldown_seconds", 0))
    return (
        "🆓 **Free User Limits**\n\n"
        f"**Daily ZIP Limit:** {free_limit}\n"
        f"**Max File Size:** {max_size} MB\n"
        f"**Cooldown Between ZIPs:** {cooldown}\n\n"
        "Select a preset below or enter a custom value:"
    )


async def _render_fsub_text(settings: dict) -> str:
    enabled = "✅ Enabled" if settings.get("force_sub_enabled") else "❌ Disabled"
    channel = settings.get("force_sub_channel") or "Not Set"
    invite = settings.get("force_sub_invite_link") or "Auto / Not Set"
    return (
        "📢 **Force Subscribe Settings**\n\n"
        f"**Status:** {enabled}\n"
        f"**Channel / Group:** `{channel}`\n"
        f"**Invite Link:** {invite}\n\n"
        "Note: Make sure the bot is an **Administrator** in the target channel."
    )


async def _render_autodelete_text(settings: dict) -> str:
    enabled = "✅ Enabled" if settings.get("auto_delete_enabled") else "❌ Disabled"
    delay = format_duration(settings.get("auto_delete_time", 300))
    return (
        "🗑 **Auto-Delete Files Settings**\n\n"
        f"**Status:** {enabled}\n"
        f"**Auto-Delete Delay:** {delay}\n\n"
        "When enabled, extracted media files sent to users are automatically deleted from chat after the configured time limit."
    )


async def _render_time_limits_text(settings: dict) -> str:
    ad_status = "Enabled" if settings.get("auto_delete_enabled") else "Disabled"
    ad_delay = format_duration(settings.get("auto_delete_time", 300))
    cooldown = format_duration(settings.get("free_cooldown_seconds", 0))
    prem_days = settings.get("premium_default_days", config.PREMIUM_DEFAULT_DAYS)
    return (
        "⏱ **Time Limits Management**\n\n"
        f"🗑 **Auto-Delete Delay:** {ad_delay} ({ad_status})\n"
        f"⏳ **Free User Cooldown:** {cooldown}\n"
        f"💎 **Default Premium Duration:** {prem_days} days\n\n"
        "Choose a time limit to configure:"
    )


async def _render_cooldown_text(settings: dict) -> str:
    cooldown = format_duration(settings.get("free_cooldown_seconds", 0))
    return (
        "⏳ **Free User Cooldown Time**\n\n"
        f"**Current Cooldown:** {cooldown}\n\n"
        "Minimum wait time required between ZIP requests for free users:"
    )


async def _run_broadcast(client: Client, status_msg: Message, source_message: Message | None = None, text_msg: str | None = None):
    users = database.users_col.find({})
    success = 0
    failed = 0

    async for user in users:
        uid = user["_id"]
        try:
            if source_message is not None:
                await source_message.copy(uid)
            else:
                await client.send_message(uid, text_msg)
            success += 1
        except FloodWait as e:
            await asyncio.sleep(e.value)
            try:
                if source_message is not None:
                    await source_message.copy(uid)
                else:
                    await client.send_message(uid, text_msg)
                success += 1
            except Exception:
                failed += 1
        except Exception:
            failed += 1

    await status_msg.edit_text(
        f"✅ **Broadcast Completed!**\n\nSent: {success}\nFailed: {failed}"
    )


# ---------------- Commands ---------------- #

@Client.on_message(filters.command("admin") & filters.private)
async def admin_panel(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return await message.reply("⛔️ Unauthorized access.")
    ADMIN_STATES.pop(message.from_user.id, None)
    await message.reply(await _render_admin_home_text(), reply_markup=admin_menu())


@Client.on_message(filters.command("addpremium") & filters.private)
async def add_premium(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        args = message.text.split()
        user_id = int(args[1])
        settings = await database.get_settings()
        default_days = settings.get("premium_default_days", config.PREMIUM_DEFAULT_DAYS)
        days = int(args[2]) if len(args) > 2 else default_days
        if days <= 0:
            return await message.reply("❌ Days must be greater than 0.")
        await database.make_premium(user_id, days)
        await message.reply(f"✅ User `{user_id}` has been granted premium for {days} days.")
    except Exception:
        await message.reply("Usage: `/addpremium <user_id> [days]`")


@Client.on_message(filters.command("removepremium") & filters.private)
async def remove_premium_cmd(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        args = message.text.split()
        user_id = int(args[1])
        await database.remove_premium(user_id)
        await message.reply(f"✅ Premium membership removed for user `{user_id}`.")
    except Exception:
        await message.reply("Usage: `/removepremium <user_id>`")


@Client.on_message(filters.command("broadcast") & filters.private)
async def broadcast_msg(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return

    if message.reply_to_message:
        status = await message.reply("📢 Broadcasting replied message...")
        return await _run_broadcast(client, status, source_message=message.reply_to_message)

    if len(message.command) < 2:
        return await message.reply("Usage: `/broadcast <your message>` or reply to any message with `/broadcast`")

    b_msg = message.text.split(None, 1)[1]
    status = await message.reply("📢 Broadcasting message...")
    await _run_broadcast(client, status, text_msg=b_msg)


# ---------------- Main Admin Navigation ---------------- #

@Client.on_callback_query(filters.regex(r"^admin_back$"))
async def admin_back_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    await _safe_edit(callback.message, await _render_admin_home_text(), reply_markup=admin_menu())
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_stats$"))
async def admin_stats(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    stats = await database.get_stats()
    text = (
        "📊 **Bot Statistics**\n\n"
        f"👥 **Total Users:** {stats['total_users']}\n"
        f"💎 **Premium Users:** {stats['premium_users']}\n"
        f"🆓 **Free Users:** {stats['free_users']}\n"
        f"🗜 **Total ZIPs Processed:** {stats['total_zips']}"
    )
    await _safe_edit(callback.message, text, reply_markup=admin_menu())
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_cancel:(.+)$"))
async def admin_cancel_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    target = callback.matches[0].group(1)
    settings = await database.get_settings()

    if target == "admin_free_limit":
        await _safe_edit(callback.message, await _render_free_limit_text(settings), reply_markup=admin_free_limit_menu(settings))
    elif target == "admin_free_maxsize":
        text = f"📦 **Free User Max File Size**\n\n**Current Limit:** {settings.get('free_max_file_size_mb', config.MAX_FILE_SIZE_MB)} MB"
        await _safe_edit(callback.message, text, reply_markup=admin_free_maxsize_menu(settings))
    elif target == "admin_fsub":
        await _safe_edit(callback.message, await _render_fsub_text(settings), reply_markup=admin_fsub_menu(settings))
    elif target == "admin_autodelete":
        await _safe_edit(callback.message, await _render_autodelete_text(settings), reply_markup=admin_autodelete_menu(settings))
    elif target == "admin_time_limits":
        await _safe_edit(callback.message, await _render_time_limits_text(settings), reply_markup=admin_time_limits_menu())
    elif target == "admin_cooldown_menu":
        await _safe_edit(callback.message, await _render_cooldown_text(settings), reply_markup=admin_cooldown_menu(settings))
    elif target == "admin_premium":
        await _safe_edit(callback.message, "💎 **Premium Management**", reply_markup=admin_premium_menu())
    else:
        await _safe_edit(callback.message, await _render_admin_home_text(), reply_markup=admin_menu())
    await callback.answer("Cancelled.")


# ---------------- Free User Limits ---------------- #

@Client.on_callback_query(filters.regex(r"^admin_free_limit$"))
async def admin_free_limit_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    settings = await database.get_settings()
    await _safe_edit(callback.message, await _render_free_limit_text(settings), reply_markup=admin_free_limit_menu(settings))
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_set_free_limit:(-?\d+)$"))
async def admin_set_free_limit_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    new_limit = int(callback.matches[0].group(1))
    settings = await database.update_settings(free_daily_limit=new_limit)
    await _safe_edit(callback.message, await _render_free_limit_text(settings), reply_markup=admin_free_limit_menu(settings))
    await callback.answer(f"Free daily limit set to: {format_free_limit(new_limit)}")


@Client.on_callback_query(filters.regex(r"^admin_free_limit_custom$"))
async def admin_free_limit_custom_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "free_limit_custom"
    await _safe_edit(
        callback.message,
        "✏️ **Set Custom Free Daily Limit**\n\n"
        "Send a whole number:\n"
        "• `5` → 5 ZIPs per day\n"
        "• `0` → Disable free extractions\n"
        "• `-1` → Unlimited for free users",
        reply_markup=admin_cancel_menu("admin_free_limit"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_free_maxsize$"))
async def admin_free_maxsize_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    settings = await database.get_settings()
    max_mb = settings.get("free_max_file_size_mb", config.MAX_FILE_SIZE_MB)
    await _safe_edit(
        callback.message,
        f"📦 **Free User Max File Size**\n\n**Current Limit:** {max_mb} MB\n\nSelect a preset or enter a custom limit in MB:",
        reply_markup=admin_free_maxsize_menu(settings),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_set_maxsize:(\d+)$"))
async def admin_set_maxsize_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    size_mb = int(callback.matches[0].group(1))
    settings = await database.update_settings(free_max_file_size_mb=size_mb)
    await _safe_edit(
        callback.message,
        f"📦 **Free User Max File Size**\n\n**Current Limit:** {size_mb} MB\n\nSelect a preset or enter a custom limit in MB:",
        reply_markup=admin_free_maxsize_menu(settings),
    )
    await callback.answer(f"Free max file size set to {size_mb} MB")


@Client.on_callback_query(filters.regex(r"^admin_free_maxsize_custom$"))
async def admin_free_maxsize_custom_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "free_maxsize_custom"
    await _safe_edit(
        callback.message,
        "✏️ **Set Custom Free Max File Size (MB)**\n\nSend a number between `1` and `2000` (in MB):",
        reply_markup=admin_cancel_menu("admin_free_maxsize"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_reset_quotas$"))
async def admin_reset_quotas_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    count = await database.reset_all_free_quotas()
    await callback.answer(f"🔄 Reset today's quota & cooldown for {count} free user(s).", show_alert=True)


# ---------------- Force Subscribe ---------------- #

@Client.on_callback_query(filters.regex(r"^admin_fsub$"))
async def admin_fsub_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    settings = await database.get_settings()
    await _safe_edit(callback.message, await _render_fsub_text(settings), reply_markup=admin_fsub_menu(settings))
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_fsub_toggle$"))
async def admin_fsub_toggle_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    settings = await database.get_settings()
    if not settings.get("force_sub_enabled") and not settings.get("force_sub_channel"):
        return await callback.answer("⚠️ Please set a Force Subscribe channel first!", show_alert=True)
    new_val = not settings.get("force_sub_enabled", False)
    settings = await database.update_settings(force_sub_enabled=new_val)
    await _safe_edit(callback.message, await _render_fsub_text(settings), reply_markup=admin_fsub_menu(settings))
    await callback.answer(f"Force Subscribe {'Enabled' if new_val else 'Disabled'}")


@Client.on_callback_query(filters.regex(r"^admin_fsub_set_channel$"))
async def admin_fsub_set_channel_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "fsub_channel"
    await _safe_edit(
        callback.message,
        "📢 **Set Force Subscribe Channel**\n\n"
        "Send one of the following:\n"
        "• Channel `@username` (e.g. `@mychannel`)\n"
        "• Channel ID (e.g. `-1001234567890`)\n"
        "• Or **forward a message** from that channel here\n\n"
        "⚠️ Make sure the bot is an **Admin** in the channel first!",
        reply_markup=admin_cancel_menu("admin_fsub"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_fsub_set_link$"))
async def admin_fsub_set_link_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    settings = await database.get_settings()
    if not settings.get("force_sub_channel"):
        return await callback.answer("⚠️ Please set a channel first!", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "fsub_link"
    await _safe_edit(
        callback.message,
        "🔗 **Set Custom Invite Link**\n\nSend the invite URL (e.g. `https://t.me/+AbCdEfGhIjKl`):",
        reply_markup=admin_cancel_menu("admin_fsub"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_fsub_clear$"))
async def admin_fsub_clear_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    settings = await database.update_settings(
        force_sub_enabled=False,
        force_sub_channel=None,
        force_sub_invite_link=None,
    )
    await _safe_edit(callback.message, await _render_fsub_text(settings), reply_markup=admin_fsub_menu(settings))
    await callback.answer("Force Subscribe channel cleared & disabled.")


# ---------------- Auto-Delete & Time Limits ---------------- #

@Client.on_callback_query(filters.regex(r"^admin_autodelete$"))
async def admin_autodelete_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    settings = await database.get_settings()
    await _safe_edit(callback.message, await _render_autodelete_text(settings), reply_markup=admin_autodelete_menu(settings))
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_autodelete_toggle$"))
async def admin_autodelete_toggle_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    settings = await database.get_settings()
    new_val = not settings.get("auto_delete_enabled", False)
    settings = await database.update_settings(auto_delete_enabled=new_val)
    await _safe_edit(callback.message, await _render_autodelete_text(settings), reply_markup=admin_autodelete_menu(settings))
    await callback.answer(f"Auto-Delete {'Enabled' if new_val else 'Disabled'}")


@Client.on_callback_query(filters.regex(r"^admin_ad_time:(\d+)$"))
async def admin_ad_time_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    seconds = int(callback.matches[0].group(1))
    settings = await database.update_settings(auto_delete_time=seconds)
    await _safe_edit(callback.message, await _render_autodelete_text(settings), reply_markup=admin_autodelete_menu(settings))
    await callback.answer(f"Auto-Delete time set to {format_duration(seconds)}")


@Client.on_callback_query(filters.regex(r"^admin_ad_time_custom$"))
async def admin_ad_time_custom_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "ad_time_custom"
    await _safe_edit(
        callback.message,
        "✏️ **Set Custom Auto-Delete Time**\n\n"
        "Send the delay duration (minimum `5s`):\n"
        "Examples: `45s`, `3m`, `15m`, `2h`, or `180` (seconds)",
        reply_markup=admin_cancel_menu("admin_autodelete"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_time_limits$"))
async def admin_time_limits_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    settings = await database.get_settings()
    await _safe_edit(callback.message, await _render_time_limits_text(settings), reply_markup=admin_time_limits_menu())
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_cooldown_menu$"))
async def admin_cooldown_menu_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    settings = await database.get_settings()
    await _safe_edit(callback.message, await _render_cooldown_text(settings), reply_markup=admin_cooldown_menu(settings))
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_cd_time:(\d+)$"))
async def admin_cd_time_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    seconds = int(callback.matches[0].group(1))
    settings = await database.update_settings(free_cooldown_seconds=seconds)
    await _safe_edit(callback.message, await _render_cooldown_text(settings), reply_markup=admin_cooldown_menu(settings))
    await callback.answer(f"Free cooldown set to {format_duration(seconds)}")


@Client.on_callback_query(filters.regex(r"^admin_cd_time_custom$"))
async def admin_cd_time_custom_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "cd_time_custom"
    await _safe_edit(
        callback.message,
        "✏️ **Set Custom Free Cooldown Time**\n\n"
        "Send a duration (`0` to disable):\n"
        "Examples: `0`, `30s`, `2m`, `1h`",
        reply_markup=admin_cancel_menu("admin_cooldown_menu"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_prem_days_custom$"))
async def admin_prem_days_custom_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "prem_days_custom"
    await _safe_edit(
        callback.message,
        "💎 **Set Default Premium Duration**\n\nSend the default number of days (e.g. `30`):",
        reply_markup=admin_cancel_menu("admin_time_limits"),
    )
    await callback.answer()


# ---------------- Premium & Broadcast Buttons ---------------- #

@Client.on_callback_query(filters.regex(r"^admin_premium$"))
async def admin_premium_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES.pop(callback.from_user.id, None)
    settings = await database.get_settings()
    stats = await database.get_stats()
    text = (
        "💎 **Premium User Management**\n\n"
        f"**Active Premium Users:** {stats['premium_users']}\n"
        f"**Default Duration:** {settings.get('premium_default_days', config.PREMIUM_DEFAULT_DAYS)} days\n\n"
        "You can also use `/addpremium <user_id> [days]` and `/removepremium <user_id>`."
    )
    await _safe_edit(callback.message, text, reply_markup=admin_premium_menu())
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_prem_add$"))
async def admin_prem_add_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "prem_add"
    settings = await database.get_settings()
    default_days = settings.get("premium_default_days", config.PREMIUM_DEFAULT_DAYS)
    await _safe_edit(
        callback.message,
        "➕ **Add Premium User**\n\n"
        f"Send `<user_id>` or `<user_id> <days>` (defaults to {default_days} days).\n"
        "Example: `123456789 30`",
        reply_markup=admin_cancel_menu("admin_premium"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_prem_remove$"))
async def admin_prem_remove_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "prem_remove"
    await _safe_edit(
        callback.message,
        "➖ **Remove Premium User**\n\nSend the `<user_id>` to remove premium from:",
        reply_markup=admin_cancel_menu("admin_premium"),
    )
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^admin_broadcast$"))
async def admin_broadcast_cb(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized.", show_alert=True)
    ADMIN_STATES[callback.from_user.id] = "broadcast"
    await _safe_edit(
        callback.message,
        "📣 **Broadcast Message**\n\nSend the message (text, photo, video, or document) you want to broadcast to all users:",
        reply_markup=admin_cancel_menu("admin_back"),
    )
    await callback.answer()


# ---------------- Interactive State Input Handler ---------------- #

@Client.on_message(
    filters.private & ~filters.command(["start", "help", "admin", "addpremium", "removepremium", "broadcast"]),
    group=-1,
)
async def handle_admin_state_input(client: Client, message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    user_id = message.from_user.id
    state = ADMIN_STATES.get(user_id)
    if not state:
        return

    await _process_admin_state(client, message, user_id, state)
    # Stop propagation AFTER processing so group=0 handlers (e.g. handle_zip) don't run
    message.stop_propagation()


async def _process_admin_state(client: Client, message: Message, user_id: int, state: str):
    text = (message.text or "").strip()
    if text.lower() == "/cancel":
        ADMIN_STATES.pop(user_id, None)
        return await message.reply("❌ Action cancelled.", reply_markup=admin_menu())

    if state == "broadcast":
        ADMIN_STATES.pop(user_id, None)
        status = await message.reply("📢 Broadcasting message...")
        return await _run_broadcast(client, status, source_message=message)

    if state == "free_limit_custom":
        try:
            limit = int(text)
            if limit < -1:
                raise ValueError
        except ValueError:
            return await message.reply(
                "❌ Please enter a valid integer (`-1` for Unlimited, `0` to disable, or `1+`).",
                reply_markup=admin_cancel_menu("admin_free_limit"),
            )
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(free_daily_limit=limit)
        return await message.reply(await _render_free_limit_text(settings), reply_markup=admin_free_limit_menu(settings))

    if state == "free_maxsize_custom":
        try:
            size_mb = int(text)
            if not (1 <= size_mb <= 2000):
                raise ValueError
        except ValueError:
            return await message.reply(
                "❌ Please enter a valid number between `1` and `2000` MB.",
                reply_markup=admin_cancel_menu("admin_free_maxsize"),
            )
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(free_max_file_size_mb=size_mb)
        return await message.reply(
            f"✅ Free Max File Size updated to **{size_mb} MB**.",
            reply_markup=admin_free_maxsize_menu(settings),
        )

    if state == "fsub_channel":
        channel_input = None
        if message.forward_from_chat:
            channel_input = message.forward_from_chat.id
        elif text:
            channel_input = text
        if not channel_input:
            return await message.reply(
                "❌ Please send a channel `@username`, `-100...` ID, or forward a message from the channel.",
                reply_markup=admin_cancel_menu("admin_fsub"),
            )
        ok, info_msg, normalized, invite_link = await verify_channel_setup(client, channel_input)
        if not ok:
            return await message.reply(info_msg, reply_markup=admin_cancel_menu("admin_fsub"))
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(
            force_sub_channel=normalized,
            force_sub_invite_link=invite_link,
            force_sub_enabled=True,
        )
        return await message.reply(
            f"{info_msg}\n\n" + await _render_fsub_text(settings),
            reply_markup=admin_fsub_menu(settings),
        )

    if state == "fsub_link":
        if not (text.startswith("https://t.me/") or text.startswith("http://t.me/")):
            return await message.reply(
                "❌ Please send a valid Telegram link starting with `https://t.me/`.",
                reply_markup=admin_cancel_menu("admin_fsub"),
            )
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(force_sub_invite_link=text)
        return await message.reply(await _render_fsub_text(settings), reply_markup=admin_fsub_menu(settings))

    if state == "ad_time_custom":
        seconds = parse_duration(text)
        if seconds is None or seconds < 5:
            return await message.reply(
                "❌ Invalid duration. Send at least `5s` (e.g. `30s`, `5m`, `1h`, or `120`).",
                reply_markup=admin_cancel_menu("admin_autodelete"),
            )
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(auto_delete_time=seconds)
        return await message.reply(await _render_autodelete_text(settings), reply_markup=admin_autodelete_menu(settings))

    if state == "cd_time_custom":
        seconds = parse_duration(text)
        if seconds is None or seconds < 0:
            return await message.reply(
                "❌ Invalid duration. Send `0` to disable, or e.g. `30s`, `2m`, `1h`.",
                reply_markup=admin_cancel_menu("admin_cooldown_menu"),
            )
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(free_cooldown_seconds=seconds)
        return await message.reply(await _render_cooldown_text(settings), reply_markup=admin_cooldown_menu(settings))

    if state == "prem_days_custom":
        try:
            days = int(text)
            if days <= 0:
                raise ValueError
        except ValueError:
            return await message.reply(
                "❌ Please enter a positive integer number of days (e.g. `30`).",
                reply_markup=admin_cancel_menu("admin_time_limits"),
            )
        ADMIN_STATES.pop(user_id, None)
        settings = await database.update_settings(premium_default_days=days)
        return await message.reply(await _render_time_limits_text(settings), reply_markup=admin_time_limits_menu())

    if state == "prem_add":
        parts = text.split()
        try:
            target_id = int(parts[0])
            settings = await database.get_settings()
            days = int(parts[1]) if len(parts) > 1 else settings.get("premium_default_days", config.PREMIUM_DEFAULT_DAYS)
            if days <= 0:
                raise ValueError
        except (ValueError, IndexError):
            return await message.reply(
                "❌ Invalid format. Send `<user_id>` or `<user_id> <days>` (e.g. `123456789 30`).",
                reply_markup=admin_cancel_menu("admin_premium"),
            )
        ADMIN_STATES.pop(user_id, None)
        await database.make_premium(target_id, days)
        return await message.reply(
            f"✅ User `{target_id}` has been granted premium for **{days} days**.",
            reply_markup=admin_premium_menu(),
        )

    if state == "prem_remove":
        try:
            target_id = int(text)
        except ValueError:
            return await message.reply(
                "❌ Invalid user ID. Send a numeric Telegram user ID.",
                reply_markup=admin_cancel_menu("admin_premium"),
            )
        ADMIN_STATES.pop(user_id, None)
        await database.remove_premium(target_id)
        return await message.reply(
            f"✅ Premium removed for user `{target_id}`.",
            reply_markup=admin_premium_menu(),
        )
