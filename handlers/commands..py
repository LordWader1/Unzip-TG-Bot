from pyrogram import Client, filters
from pyrogram.errors import MessageNotModified
from pyrogram.types import Message, CallbackQuery
import database
import config
from keyboards.menus import main_menu

WELCOME_TEXT = (
    "👋 **Welcome to ZIP Extractor Bot!**\n\n"
    "Send me any `.zip` file, and I will securely extract it and upload all supported media files back to you.\n\n"
    "**Supported Media:** Videos, Audios, Images, and Documents.\n\n"
    "💎 **Premium Feature — Split ZIPs:**\n"
    "Use `/split` (or send `.zip.001` / `.z01` parts directly) to merge and extract multi-part ZIP archives, then run `/extract` (or tap **Extract Now**)."
)

async def _safe_edit(message: Message, text: str, reply_markup):
    try:
        await message.edit(text, reply_markup=reply_markup)
    except MessageNotModified:
        pass

@Client.on_message(filters.command(["start", "help"]) & filters.private)
async def start_command(client: Client, message: Message):
    if not message.from_user:
        return
    await database.get_user(message.from_user.id) # Register user
    await message.reply(WELCOME_TEXT, reply_markup=main_menu())

@Client.on_callback_query(filters.regex("^my_profile$"))
async def profile_callback(client: Client, callback: CallbackQuery):
    await callback.answer()
    is_premium = await database.is_user_premium(callback.from_user.id)
    user = await database.get_user(callback.from_user.id)
    plan = "💎 Premium" if is_premium else "🆓 Free"
    limit = "Unlimited" if (is_premium and config.PREMIUM_DAILY_LIMIT == 0) else (config.PREMIUM_DAILY_LIMIT if is_premium else config.FREE_DAILY_LIMIT)
    
    text = (
        f"👤 **Your Profile**\n"
        f"**ID:** `{callback.from_user.id}`\n"
        f"**Plan:** {plan}\n"
        f"**Daily Limit:** {limit}\n"
        f"**Used Today:** {user.get('daily_count', 0)}\n"
    )
    if is_premium and user.get("premium_expiry"):
        expiry_local = database._to_aware_tz(user["premium_expiry"])
        text += f"**Premium Expires:** {expiry_local.strftime('%Y-%m-%d %H:%M')}\n"
        
    await _safe_edit(callback.message, text, main_menu())

@Client.on_callback_query(filters.regex("^premium_info$"))
async def premium_info_callback(client: Client, callback: CallbackQuery):
    await callback.answer()
    text = (
        "💎 **Premium Membership**\n\n"
        "Upgrade to Premium to unlock:\n"
        "• **Unlimited ZIP extractions** (bypass daily free tier limits)\n"
        "• **Split ZIP extraction** (`.zip.001`/`.zip.002`, `.z01` + `.zip`, `.zip.part1`)\n\n"
        "Contact the administrators to upgrade your account."
    )
    await _safe_edit(callback.message, text, main_menu())
    
@Client.on_callback_query(filters.regex("^help_menu$"))
async def help_callback(client: Client, callback: CallbackQuery):
    await callback.answer()
    await database.get_user(callback.from_user.id)
    await _safe_edit(callback.message, WELCOME_TEXT, main_menu())
