from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import config


def main_menu() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton("👤 My Profile", callback_data="my_profile"),
            InlineKeyboardButton("💎 Premium Info", callback_data="premium_info"),
        ],
    ]
    social_row = []
    if config.CHANNEL_USERNAME:
        social_row.append(InlineKeyboardButton("📢 Updates Channel", url=config.CHANNEL_URL))
    if config.OWNER_USERNAME:
        social_row.append(InlineKeyboardButton("👨‍💻 Owner", url=config.OWNER_URL))
    if social_row:
        rows.append(social_row)
    rows.append([InlineKeyboardButton("❓ Help", callback_data="help_menu")])
    return InlineKeyboardMarkup(rows)


def premium_contact_keyboard() -> InlineKeyboardMarkup:
    rows = []
    if config.OWNER_USERNAME:
        rows.append([InlineKeyboardButton(f"👨‍💻 Contact Owner ({config.OWNER_USERNAME})", url=config.OWNER_URL)])
    if config.CHANNEL_USERNAME:
        rows.append([InlineKeyboardButton(f"📢 Join {config.CHANNEL_USERNAME}", url=config.CHANNEL_URL)])
    return InlineKeyboardMarkup(rows)


def force_sub_keyboard(invite_link: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Join Channel", url=invite_link)],
        [InlineKeyboardButton("✅ I Joined / Try Again", callback_data="check_fsub")],
    ])


def admin_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 Bot Stats", callback_data="admin_stats"),
            InlineKeyboardButton("💎 Premium Users", callback_data="admin_premium"),
        ],
        [
            InlineKeyboardButton("🆓 Free User Limits", callback_data="admin_free_limit"),
            InlineKeyboardButton("📢 Force Subscribe", callback_data="admin_fsub"),
        ],
        [
            InlineKeyboardButton("🗑 Auto-Delete Files", callback_data="admin_autodelete"),
            InlineKeyboardButton("⏱ Time Limits", callback_data="admin_time_limits"),
        ],
        [InlineKeyboardButton("📣 Broadcast", callback_data="admin_broadcast")],
    ])


def admin_free_limit_menu(settings: dict) -> InlineKeyboardMarkup:
    current = settings.get("free_daily_limit", 3)

    def _lbl(val: int, text: str) -> str:
        return f"✓ {text}" if current == val else text

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(_lbl(1, "1/day"), callback_data="admin_set_free_limit:1"),
            InlineKeyboardButton(_lbl(2, "2/day"), callback_data="admin_set_free_limit:2"),
            InlineKeyboardButton(_lbl(3, "3/day"), callback_data="admin_set_free_limit:3"),
        ],
        [
            InlineKeyboardButton(_lbl(5, "5/day"), callback_data="admin_set_free_limit:5"),
            InlineKeyboardButton(_lbl(10, "10/day"), callback_data="admin_set_free_limit:10"),
            InlineKeyboardButton(_lbl(20, "20/day"), callback_data="admin_set_free_limit:20"),
        ],
        [
            InlineKeyboardButton(_lbl(0, "🚫 Disable (0)"), callback_data="admin_set_free_limit:0"),
            InlineKeyboardButton(_lbl(-1, "♾ Unlimited"), callback_data="admin_set_free_limit:-1"),
        ],
        [InlineKeyboardButton("✏️ Custom Daily Limit", callback_data="admin_free_limit_custom")],
        [
            InlineKeyboardButton("📦 Max File Size", callback_data="admin_free_maxsize"),
            InlineKeyboardButton("🔄 Reset Free Quotas", callback_data="admin_reset_quotas"),
        ],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_back")],
    ])


def admin_free_maxsize_menu(settings: dict) -> InlineKeyboardMarkup:
    current = settings.get("free_max_file_size_mb", 2000)

    def _lbl(val: int, text: str) -> str:
        return f"✓ {text}" if current == val else text

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(_lbl(50, "50 MB"), callback_data="admin_set_maxsize:50"),
            InlineKeyboardButton(_lbl(100, "100 MB"), callback_data="admin_set_maxsize:100"),
            InlineKeyboardButton(_lbl(250, "250 MB"), callback_data="admin_set_maxsize:250"),
        ],
        [
            InlineKeyboardButton(_lbl(500, "500 MB"), callback_data="admin_set_maxsize:500"),
            InlineKeyboardButton(_lbl(1000, "1000 MB"), callback_data="admin_set_maxsize:1000"),
            InlineKeyboardButton(_lbl(2000, "2000 MB"), callback_data="admin_set_maxsize:2000"),
        ],
        [InlineKeyboardButton("✏️ Custom Size (MB)", callback_data="admin_free_maxsize_custom")],
        [InlineKeyboardButton("🔙 Back to Free Limits", callback_data="admin_free_limit")],
    ])


def admin_fsub_menu(settings: dict) -> InlineKeyboardMarkup:
    enabled = settings.get("force_sub_enabled", False)
    toggle_text = "🔴 Disable Force Sub" if enabled else "🟢 Enable Force Sub"

    return InlineKeyboardMarkup([
        [InlineKeyboardButton(toggle_text, callback_data="admin_fsub_toggle")],
        [
            InlineKeyboardButton("📢 Set Channel / ID", callback_data="admin_fsub_set_channel"),
            InlineKeyboardButton("🔗 Custom Invite Link", callback_data="admin_fsub_set_link"),
        ],
        [InlineKeyboardButton("🗑 Clear Channel", callback_data="admin_fsub_clear")],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_back")],
    ])


def admin_autodelete_menu(settings: dict) -> InlineKeyboardMarkup:
    enabled = settings.get("auto_delete_enabled", False)
    current = settings.get("auto_delete_time", 300)
    toggle_text = "🔴 Disable Auto-Delete" if enabled else "🟢 Enable Auto-Delete"

    def _lbl(val: int, text: str) -> str:
        return f"✓ {text}" if current == val else text

    return InlineKeyboardMarkup([
        [InlineKeyboardButton(toggle_text, callback_data="admin_autodelete_toggle")],
        [
            InlineKeyboardButton(_lbl(30, "30s"), callback_data="admin_ad_time:30"),
            InlineKeyboardButton(_lbl(60, "1m"), callback_data="admin_ad_time:60"),
            InlineKeyboardButton(_lbl(300, "5m"), callback_data="admin_ad_time:300"),
        ],
        [
            InlineKeyboardButton(_lbl(600, "10m"), callback_data="admin_ad_time:600"),
            InlineKeyboardButton(_lbl(1800, "30m"), callback_data="admin_ad_time:1800"),
            InlineKeyboardButton(_lbl(3600, "1h"), callback_data="admin_ad_time:3600"),
        ],
        [InlineKeyboardButton("✏️ Custom Auto-Delete Time", callback_data="admin_ad_time_custom")],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_back")],
    ])


def admin_time_limits_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🗑 Auto-Delete Time", callback_data="admin_autodelete"),
            InlineKeyboardButton("⏳ Free Cooldown Time", callback_data="admin_cooldown_menu"),
        ],
        [InlineKeyboardButton("💎 Default Premium Days", callback_data="admin_prem_days_custom")],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_back")],
    ])


def admin_cooldown_menu(settings: dict) -> InlineKeyboardMarkup:
    current = settings.get("free_cooldown_seconds", 0)

    def _lbl(val: int, text: str) -> str:
        return f"✓ {text}" if current == val else text

    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(_lbl(0, "Off (0s)"), callback_data="admin_cd_time:0"),
            InlineKeyboardButton(_lbl(30, "30s"), callback_data="admin_cd_time:30"),
            InlineKeyboardButton(_lbl(60, "1m"), callback_data="admin_cd_time:60"),
        ],
        [
            InlineKeyboardButton(_lbl(120, "2m"), callback_data="admin_cd_time:120"),
            InlineKeyboardButton(_lbl(300, "5m"), callback_data="admin_cd_time:300"),
            InlineKeyboardButton(_lbl(600, "10m"), callback_data="admin_cd_time:600"),
        ],
        [InlineKeyboardButton("✏️ Custom Cooldown Time", callback_data="admin_cd_time_custom")],
        [InlineKeyboardButton("🔙 Back to Time Limits", callback_data="admin_time_limits")],
    ])


def admin_premium_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("➕ Add Premium", callback_data="admin_prem_add"),
            InlineKeyboardButton("➖ Remove Premium", callback_data="admin_prem_remove"),
        ],
        [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="admin_back")],
    ])


def admin_cancel_menu(back_callback: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("❌ Cancel", callback_data=f"admin_cancel:{back_callback}")],
    ])
