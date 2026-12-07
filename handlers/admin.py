from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery
import database
import config
from keyboards.menus import admin_menu

def is_admin(user_id: int):
    return user_id in config.ADMIN_IDS

@Client.on_message(filters.command("admin") & filters.private)
async def admin_panel(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return await message.reply("⛔️ Unauthorized access.")
    await message.reply("👑 **Admin Panel**", reply_markup=admin_menu())

@Client.on_callback_query(filters.regex("admin_stats"))
async def admin_stats(client: Client, callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    total, premium = await database.get_stats()
    text = f"📊 **Bot Statistics**\n\n👥 Total Users: {total}\n💎 Premium Users: {premium}"
    await callback.message.edit(text, reply_markup=admin_menu())

# Example Admin command to give premium: /addpremium <user_id> <days>
@Client.on_message(filters.command("addpremium") & filters.private)
async def add_premium(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return
    try:
        args = message.text.split()
        user_id = int(args[1])
        days = int(args[2]) if len(args) > 2 else config.PREMIUM_DEFAULT_DAYS
        await database.make_premium(user_id, days)
        await message.reply(f"✅ User `{user_id}` has been granted premium for {days} days.")
    except Exception:
        await message.reply("Usage: `/addpremium <user_id> [days]`")

# Broadcast command: /broadcast <message>
@Client.on_message(filters.command("broadcast") & filters.private)
async def broadcast_msg(client: Client, message: Message):
    if not is_admin(message.from_user.id):
        return
    
    if len(message.command) < 2:
        return await message.reply("Usage: `/broadcast <your message>`")
    
    b_msg = message.text.split(None, 1)[1]
    users = database.users_col.find({})
    
    success = 0
    failed = 0
    status = await message.reply("📢 Broadcasting message...")
    
    async for user in users:
        try:
            await client.send_message(user["_id"], b_msg)
            success += 1
        except Exception:
            failed += 1
            
    await status.edit(f"✅ **Broadcast Completed!**\n\nSent: {success}\nFailed: {failed}")
