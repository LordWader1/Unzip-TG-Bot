import os
import time
import uuid
from pyrogram import Client, filters
from pyrogram.types import Message
import config
import database
from keyboards.menus import premium_contact_keyboard
from services.media_uploader import scan_and_upload
from services.zip_extractor import extract_zip
from utils.auto_delete import schedule_auto_delete
from utils.force_sub import check_force_sub, send_force_sub_prompt
from utils.helpers import clean_up, format_duration
from utils.progress import progress_for_pyrogram


@Client.on_message(filters.document & filters.private)
async def handle_zip(client: Client, message: Message):
    file_name = message.document.file_name or ""
    if not file_name.lower().endswith(".zip"):
        return await message.reply("❌ Please send a valid .zip file.")

    user_id = message.from_user.id

    # 1. Force Subscribe Check
    ok, invite_link = await check_force_sub(client, user_id)
    if not ok:
        return await send_force_sub_prompt(message, invite_link)

    # 2. Check File Size Limit before consuming quota
    user = await database.get_user(user_id)
    settings = await database.get_settings()
    is_premium = user.get("is_premium", False)
    max_mb = config.MAX_FILE_SIZE_MB if is_premium else settings.get("free_max_file_size_mb", config.MAX_FILE_SIZE_MB)
    if max_mb > 0 and message.document.file_size and message.document.file_size > max_mb * 1024 * 1024:
        if is_premium:
            return await message.reply(f"🚫 File too large! Your maximum allowed ZIP size is **{max_mb} MB**.")
        return await message.reply(
            f"🚫 File too large! Your maximum allowed ZIP size is **{max_mb} MB**.\n"
            f"Contact {config.OWNER_USERNAME} to upgrade to Premium for higher file size limits.",
            reply_markup=premium_contact_keyboard(),
        )

    # 3. Check Daily Limit & Cooldown
    allowed, reason, info = await database.check_user_access(user_id)
    if not allowed:
        if reason == "premium_limit":
            return await message.reply(f"🚫 You have reached your premium daily limit of {info['limit']} ZIPs.")
        if reason == "free_disabled":
            return await message.reply(
                f"🚫 Free tier extractions are currently disabled by the admin.\n"
                f"Contact {config.OWNER_USERNAME} to upgrade to Premium.",
                reply_markup=premium_contact_keyboard(),
            )
        if reason == "cooldown":
            return await message.reply(
                f"⏳ Please wait **{format_duration(info['remaining'])}** before sending another ZIP file."
            )
        return await message.reply(
            f"🚫 You have reached your Free Tier daily limit of **{info['limit']}** ZIP(s).\n"
            f"Contact {config.OWNER_USERNAME} to upgrade to Premium for unlimited access.",
            reply_markup=premium_contact_keyboard(),
        )

    status_msg = await message.reply("⏳ Downloading your ZIP file...")

    job_id = str(uuid.uuid4())
    zip_path = os.path.join("downloads", f"{job_id}.zip")
    extract_path = os.path.join("temp", job_id)
    sent_message_ids: list[int] = []

    try:
        # 1. Download
        start_time = time.time()
        await client.download_media(
            message,
            file_name=zip_path,
            progress=progress_for_pyrogram,
            progress_args=("⬇️ Downloading...", status_msg, start_time),
        )

        # 2. Extract
        await status_msg.edit("🗜 Extracting archive. This may take a moment...")
        await extract_zip(zip_path, extract_path)

        # 3. Upload Media
        await status_msg.edit("📤 Scanning and uploading media files...")
        total_found, uploaded, sent_message_ids = await scan_and_upload(client, message, extract_path)

        if total_found == 0:
            await status_msg.edit("⚠️ Extraction complete, but no supported media files were found inside.")
        else:
            latest_settings = await database.get_settings()
            ad_enabled = latest_settings.get("auto_delete_enabled", False)
            ad_delay = latest_settings.get("auto_delete_time", 300)

            summary = f"✅ **Process Completed!**\nFound: {total_found}\nSuccessfully Uploaded: {uploaded}"
            if sent_message_ids and ad_enabled and ad_delay > 0:
                summary += f"\n\n⏳ **Auto-Delete:** Uploaded files will be deleted in **{format_duration(ad_delay)}**."
                await status_msg.edit(summary)
                await schedule_auto_delete(
                    client=client,
                    chat_id=message.chat.id,
                    message_ids=sent_message_ids,
                    delay_seconds=ad_delay,
                    status_message_id=status_msg.id,
                )
            else:
                await status_msg.edit(summary)

    except Exception as e:
        await status_msg.edit(f"❌ An error occurred during processing:\n`{str(e)}`")
        if sent_message_ids:
            latest_settings = await database.get_settings()
            if latest_settings.get("auto_delete_enabled") and latest_settings.get("auto_delete_time", 0) > 0:
                await schedule_auto_delete(
                    client=client,
                    chat_id=message.chat.id,
                    message_ids=sent_message_ids,
                    delay_seconds=latest_settings["auto_delete_time"],
                )
    finally:
        # Cleanup temp files securely
        clean_up(zip_path)
        clean_up(extract_path)
