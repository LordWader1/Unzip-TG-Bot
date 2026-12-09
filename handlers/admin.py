import asyncio
from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery
import database
import config
from keyboards.menus import admin_menu
from utils.helpers import run_with_floodwait, safe_edit


def is_admin(user_id: int):
    return user_id in config.ADMIN_IDS


@Client.on_message(filters.command("admin") & filters.private)
async def admin_panel(client: Client, message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return await message.reply("⛔️ Unauthorized access.")
    await message.reply("👑 **Admin Panel**", reply_markup=admin_menu())


@Client.on_callback_query(filters.regex("^admin_stats$"))
async def admin_stats(client: Client, callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized access.", show_alert=True)
    await callback.answer()
    total, premium = await database.get_stats()
    text = f"📊 **Bot Statistics**\n\n👥 Total Users: {total}\n💎 Active Premium Users: {premium}"
    await safe_edit(callback.message, text, reply_markup=admin_menu())


@Client.on_callback_query(filters.regex("^admin_broadcast$"))
async def admin_broadcast_callback(client: Client, callback: CallbackQuery):
    if not callback.from_user or not is_admin(callback.from_user.id):
        return await callback.answer("⛔️ Unauthorized access.", show_alert=True)
    await callback.answer()
    text = (
        "📢 **Broadcast Instructions**\n\n"
        "Send `/broadcast <your message>` to text all users, "
        "or reply to any message (text or media) with `/broadcast`."
    )
    await safe_edit(callback.message, text, reply_markup=admin_menu())


# Example Admin command to give premium: /addpremium <user_id> <days>
@Client.on_message(filters.command("addpremium") & filters.private)
async def add_premium(client: Client, message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return
    try:
        args = message.text.split()
        user_id = int(args[1])
        days = int(args[2]) if len(args) > 2 else config.PREMIUM_DEFAULT_DAYS
        await database.make_premium(user_id, days)
        await message.reply(f"✅ User `{user_id}` has been granted premium for {days} days.")
    except Exception:
        await message.reply("Usage: `/addpremium <user_id> [days]`")


# Broadcast command: /broadcast <message> (or reply to a message with /broadcast)
@Client.on_message(filters.command("broadcast") & filters.private)
async def broadcast_msg(client: Client, message: Message):
    if not message.from_user or not is_admin(message.from_user.id):
        return

    reply_msg = message.reply_to_message
    has_text = len(message.command) >= 2
    if not reply_msg and not has_text:
        return await message.reply("Usage: `/broadcast <your message>` or reply to a message with `/broadcast`")

    b_msg = message.text.split(None, 1)[1] if has_text else None
    users = database.users_col.find({}, {"_id": 1})

    success = 0
    failed = 0
    status = await message.reply("📢 Broadcasting message...")

    async for user in users:
        try:
            if reply_msg and not has_text:
                await run_with_floodwait(reply_msg.copy, user["_id"])
            else:
                await run_with_floodwait(client.send_message, user["_id"], b_msg)
            success += 1
            await asyncio.sleep(0.05)
        except Exception:
            failed += 1

    await safe_edit(status, f"✅ **Broadcast Completed!**\n\nSent: {success}\nFailed: {failed}")
