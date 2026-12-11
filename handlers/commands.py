from pyrogram import Client, filters
from pyrogram.errors import MessageNotModified
from pyrogram.types import CallbackQuery, Message
import config
import database
from handlers.admin import ADMIN_STATES
from keyboards.menus import force_sub_keyboard, main_menu
from utils.force_sub import check_force_sub, send_force_sub_prompt
from utils.helpers import format_duration, format_free_limit

WELCOME_TEXT = (
    "👋 **Welcome to ZIP Extractor Bot!**\n\n"
    "Send me any ZIP file, and I will securely extract it and upload all supported media files back to you.\n\n"
    "**Supported:** Videos, Audios, Images, and Documents.\n\n"
    f"📢 **Updates Channel:** {config.CHANNEL_USERNAME}\n"
    f"👨‍💻 **Owner:** {config.OWNER_USERNAME}"
)


async def _safe_edit(message: Message, text: str, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup)
    except MessageNotModified:
        pass


@Client.on_message(filters.command(["start", "help"]) & filters.private)
async def start_command(client: Client, message: Message):
    user_id = message.from_user.id
    ADMIN_STATES.pop(user_id, None)
    await database.get_user(user_id)

    ok, invite_link = await check_force_sub(client, user_id)
    if not ok:
        return await send_force_sub_prompt(message, invite_link)

    await message.reply(WELCOME_TEXT, reply_markup=main_menu())


@Client.on_callback_query(filters.regex(r"^check_fsub$"))
async def check_fsub_callback(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    await database.get_user(user_id)
    ok, invite_link = await check_force_sub(client, user_id)
    if not ok:
        if invite_link:
            try:
                await callback.message.edit_reply_markup(force_sub_keyboard(invite_link))
            except MessageNotModified:
                pass
        return await callback.answer("❌ You haven't joined the channel yet! Please join first.", show_alert=True)

    await callback.answer("✅ Verified! Welcome.")
    await _safe_edit(callback.message, WELCOME_TEXT, reply_markup=main_menu())


@Client.on_callback_query(filters.regex(r"^my_profile$"))
async def profile_callback(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    ok, invite_link = await check_force_sub(client, user_id)
    if not ok:
        await callback.answer("📢 Please join our channel first.", show_alert=True)
        return await send_force_sub_prompt(callback.message, invite_link)

    user = await database.get_user(user_id)
    settings = await database.get_settings()
    is_prem = user.get("is_premium", False)
    plan = "💎 Premium" if is_prem else "🆓 Free"

    if is_prem:
        limit = "♾ Unlimited" if config.PREMIUM_DAILY_LIMIT == 0 else f"{config.PREMIUM_DAILY_LIMIT} ZIPs/day"
        max_size = f"{config.MAX_FILE_SIZE_MB} MB"
        cooldown_line = ""
    else:
        limit = format_free_limit(settings.get("free_daily_limit", config.FREE_DAILY_LIMIT))
        max_size = f"{settings.get('free_max_file_size_mb', config.MAX_FILE_SIZE_MB)} MB"
        cd = settings.get("free_cooldown_seconds", 0)
        cooldown_line = f"**Cooldown:** {format_duration(cd)}\n" if cd > 0 else ""

    text = (
        f"👤 **Your Profile**\n\n"
        f"**ID:** `{user_id}`\n"
        f"**Plan:** {plan}\n"
        f"**Daily Limit:** {limit}\n"
        f"**Used Today:** {user.get('daily_count', 0)}\n"
        f"**Max File Size:** {max_size}\n"
        f"{cooldown_line}"
    )

    if is_prem and user.get("premium_expiry"):
        expiry_local = database._as_utc(user["premium_expiry"]).astimezone(database.tz)
        text += f"**Premium Expires:** {expiry_local.strftime('%Y-%m-%d %H:%M %Z')}\n"

    if settings.get("auto_delete_enabled") and settings.get("auto_delete_time", 0) > 0:
        text += f"\n⏳ **Auto-Delete:** Files are deleted after {format_duration(settings['auto_delete_time'])}.\n"

    await _safe_edit(callback.message, text, reply_markup=main_menu())
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^premium_info$"))
async def premium_info_callback(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    ok, invite_link = await check_force_sub(client, user_id)
    if not ok:
        await callback.answer("📢 Please join our channel first.", show_alert=True)
        return await send_force_sub_prompt(callback.message, invite_link)

    text = (
        "💎 **Premium Membership**\n\n"
        "Unlock unlimited ZIP file extractions and bypass daily free tier limits and cooldowns.\n\n"
        f"👨‍💻 Contact Owner ({config.OWNER_USERNAME}) to upgrade your account.\n"
        f"📢 Official Channel: {config.CHANNEL_USERNAME}"
    )
    await _safe_edit(callback.message, text, reply_markup=main_menu())
    await callback.answer()


@Client.on_callback_query(filters.regex(r"^help_menu$"))
async def help_callback(client: Client, callback: CallbackQuery):
    user_id = callback.from_user.id
    ok, invite_link = await check_force_sub(client, user_id)
    if not ok:
        await callback.answer("📢 Please join our channel first.", show_alert=True)
        return await send_force_sub_prompt(callback.message, invite_link)

    await _safe_edit(callback.message, WELCOME_TEXT, reply_markup=main_menu())
    await callback.answer()
