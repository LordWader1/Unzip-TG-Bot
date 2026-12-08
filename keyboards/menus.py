from pyrogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def main_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👤 My Profile", callback_data="my_profile"),
         InlineKeyboardButton("💎 Premium Info", callback_data="premium_info")],
        [InlineKeyboardButton("📦 Split ZIP (Premium)", callback_data="split_zip_menu"),
         InlineKeyboardButton("❓ Help", callback_data="help_menu")]
    ])

def split_session_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Extract Now", callback_data="split_extract"),
         InlineKeyboardButton("❌ Cancel", callback_data="split_cancel")]
    ])

def admin_menu():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Bot Stats", callback_data="admin_stats")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast")]
    ])
