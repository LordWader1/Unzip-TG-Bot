from pyrogram import Client, filters
from pyrogram.types import Message, CallbackQuery
import asyncio
import os
import time
import uuid
import zipfile
import config
import database
from keyboards.menus import split_session_menu
from services.zip_extractor import (
    extract_zip,
    extract_split_zip,
    parse_split_zip_filename,
    parse_volume_final_zip,
    validate_split_parts,
)
from services.media_uploader import scan_and_upload
from utils.progress import progress_for_pyrogram
from utils.helpers import clean_up, format_bytes, run_with_floodwait, safe_edit

PREMIUM_ONLY_SPLIT_MSG = (
    "💎 **Premium Feature Only**\n\n"
    "Extracting split ZIP files (`.zip.001` / `.zip.002`, `.z01` + `.zip`, etc.) "
    "is exclusively available for **Premium** users.\n\n"
    "Contact the administrators to upgrade your account."
)

SPLIT_INSTRUCTIONS = (
    "📦 **Split ZIP Mode Activated**\n\n"
    "Send all parts of your split ZIP archive (one by one or as a batch):\n"
    "• `archive.zip.001`, `archive.zip.002`, ...\n"
    "• `archive.z01`, `archive.z02`, ..., `archive.zip`\n"
    "• `archive.zip.part1`, `archive.zip.part2`, ...\n\n"
    "When all parts are added, tap **✅ Extract Now** or send `/extract`.\n"
    "Send `/cancel` anytime to exit split mode."
)

# Per-user split ZIP collection sessions and locks
split_sessions = {}
user_locks = {}


def _get_user_lock(user_id: int) -> asyncio.Lock:
    lock = user_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        user_locks[user_id] = lock
    return lock


def _sort_session_parts(parts_dict: dict, mode: str):
    """Return `(ordered_part_entries, final_zip_entry)` for a split session."""
    entries = list(parts_dict.values())
    if mode == "volume":
        volumes = sorted(
            (e for e in entries if not e["meta"]["is_final_zip"]),
            key=lambda e: e["meta"]["part_num"],
        )
        final_zip = next((e for e in entries if e["meta"]["is_final_zip"]), None)
        return volumes, final_zip

    ordered = sorted(entries, key=lambda e: e["meta"]["part_num"])
    return ordered, None


def _format_session_status(session: dict, header: str = "📦 **Split ZIP Queue**") -> str:
    mode = session["mode"]
    base = session["base"]
    ordered, final_zip = _sort_session_parts(session["parts"], mode)
    all_entries = ordered + ([final_zip] if final_zip else [])

    total_size = sum(e["size"] for e in all_entries)
    lines = [
        header,
        f"**Archive:** `{base}`",
        f"**Parts Queued:** {len(all_entries)} ({format_bytes(total_size)})",
        "",
    ]

    preview = all_entries[:15]
    for e in preview:
        lines.append(f"• `{e['filename']}` ({format_bytes(e['size'])})")
    if len(all_entries) > 15:
        lines.append(f"• ... and {len(all_entries) - 15} more part(s)")

    ok, err = validate_split_parts([e["meta"] for e in all_entries], mode, base)
    lines.append("")
    if ok:
        lines.append("✅ All parts look complete! Tap **✅ Extract Now** or send `/extract`.")
    else:
        lines.append(f"ℹ️ {err}")
    return "\n".join(lines)


async def _start_split_session(user_id: int, target_message: Message):
    if not await database.is_user_premium(user_id):
        return await target_message.reply(PREMIUM_ONLY_SPLIT_MSG)

    lock = _get_user_lock(user_id)
    async with lock:
        existing = split_sessions.get(user_id)
        if existing and existing.get("processing"):
            return await target_message.reply("⏳ A split ZIP extraction is already running. Please wait for it to finish.")
        split_sessions[user_id] = {
            "mode": None,
            "base": None,
            "parts": {},
            "processing": False,
        }

    await target_message.reply(SPLIT_INSTRUCTIONS, reply_markup=split_session_menu())


async def _check_and_reserve_quota(user_id: int, target_message: Message) -> bool:
    allowed, is_premium = await database.reserve_quota(user_id)
    if allowed:
        return True
    if is_premium:
        await run_with_floodwait(target_message.reply, "🚫 You have reached your premium daily limit.")
    else:
        await run_with_floodwait(
            target_message.reply,
            f"🚫 You have reached your Free Tier daily limit of {config.FREE_DAILY_LIMIT} ZIPs. "
            "Please upgrade to premium for unlimited access.",
        )
    return False


async def _run_split_extraction(client: Client, user_id: int, target_message: Message):
    lock = _get_user_lock(user_id)
    async with lock:
        session = split_sessions.get(user_id)
        if not session or not session["parts"]:
            return await target_message.reply("⚠️ No split ZIP parts queued. Use `/split` and send your split files first.")

        if session.get("processing"):
            return await target_message.reply("⏳ Split ZIP extraction is already in progress.")

        if not await database.is_user_premium(user_id):
            split_sessions.pop(user_id, None)
            return await target_message.reply(PREMIUM_ONLY_SPLIT_MSG)

        mode = session["mode"]
        base = session["base"]
        ordered, final_zip = _sort_session_parts(session["parts"], mode)
        all_entries = ordered + ([final_zip] if final_zip else [])

        ok, err = validate_split_parts([e["meta"] for e in all_entries], mode, base)
        if not ok:
            return await target_message.reply(
                f"⚠️ **Cannot extract yet:**\n{err}",
                reply_markup=split_session_menu(),
            )

        if not await _check_and_reserve_quota(user_id, target_message):
            return

        session["processing"] = True

    job_id = str(uuid.uuid4())
    job_download_dir = os.path.join("downloads", job_id)
    merged_zip_path = os.path.join("downloads", f"{job_id}_merged.zip")
    extract_path = os.path.join("temp", job_id)
    os.makedirs(job_download_dir, exist_ok=True)

    status_msg = await run_with_floodwait(
        target_message.reply, f"⏳ Preparing to download {len(all_entries)} split part(s)..."
    )
    extraction_succeeded = False

    try:
        volume_paths = []
        final_zip_path = None
        total_parts = len(all_entries)

        for idx, entry in enumerate(all_entries, start=1):
            local_part_path = os.path.join(job_download_dir, f"part_{idx:04d}.bin")
            start_time = time.time()
            downloaded_path = await client.download_media(
                entry["message"],
                file_name=local_part_path,
                progress=progress_for_pyrogram,
                progress_args=(f"⬇️ Downloading part {idx}/{total_parts} ({entry['filename']})", status_msg, start_time),
            )
            if not downloaded_path or not os.path.exists(local_part_path):
                raise RuntimeError(f"Failed to download part `{entry['filename']}`.")
            if entry["meta"]["is_final_zip"]:
                final_zip_path = local_part_path
            else:
                volume_paths.append(local_part_path)

        await safe_edit(status_msg, "🔗 Merging and extracting split ZIP archive. This may take a moment...")
        await extract_split_zip(
            volume_paths,
            mode,
            merged_zip_path,
            extract_path,
            final_zip_path=final_zip_path,
        )
        extraction_succeeded = True

        await safe_edit(status_msg, "📤 Scanning and uploading media files...")
        total_found, uploaded = await scan_and_upload(client, target_message, extract_path)

        if total_found == 0:
            await safe_edit(status_msg, "⚠️ Extraction complete, but no supported media files were found inside.")
        else:
            await safe_edit(
                status_msg,
                f"✅ **Split ZIP Process Completed!**\nFound: {total_found}\nSuccessfully Uploaded: {uploaded}"
            )
    except Exception as e:
        if not extraction_succeeded:
            await database.refund_quota(user_id)
        await safe_edit(status_msg, f"❌ An error occurred during split ZIP processing:\n`{str(e)}`")
    finally:
        clean_up(job_download_dir)
        clean_up(merged_zip_path)
        clean_up(extract_path)
        async with lock:
            split_sessions.pop(user_id, None)


@Client.on_message(filters.command(["split", "splitzip"]) & filters.private)
async def split_command(client: Client, message: Message):
    if not message.from_user:
        return
    await _start_split_session(message.from_user.id, message)


@Client.on_message(filters.command(["extract", "done"]) & filters.private)
async def extract_command(client: Client, message: Message):
    if not message.from_user:
        return
    await _run_split_extraction(client, message.from_user.id, message)


@Client.on_message(filters.command("cancel") & filters.private)
async def cancel_command(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    lock = _get_user_lock(user_id)
    async with lock:
        session = split_sessions.get(user_id)
        if not session:
            return await message.reply("ℹ️ You don't have an active split ZIP session.")
        if session.get("processing"):
            return await message.reply("⏳ Extraction is already running and cannot be cancelled now.")
        split_sessions.pop(user_id, None)
    await message.reply("❌ Split ZIP session cancelled.")


@Client.on_callback_query(filters.regex("^split_zip_menu$"))
async def split_zip_menu_callback(client: Client, callback: CallbackQuery):
    if not callback.from_user:
        return
    await callback.answer()
    await _start_split_session(callback.from_user.id, callback.message)


@Client.on_callback_query(filters.regex("^split_extract$"))
async def split_extract_callback(client: Client, callback: CallbackQuery):
    if not callback.from_user:
        return
    await callback.answer()
    await _run_split_extraction(client, callback.from_user.id, callback.message)


@Client.on_callback_query(filters.regex("^split_cancel$"))
async def split_cancel_callback(client: Client, callback: CallbackQuery):
    if not callback.from_user:
        return
    await callback.answer()
    user_id = callback.from_user.id
    lock = _get_user_lock(user_id)
    async with lock:
        session = split_sessions.get(user_id)
        if not session:
            await safe_edit(callback.message, "ℹ️ Split ZIP session is no longer active.")
            return
        if session.get("processing"):
            return await callback.message.reply("⏳ Extraction is already running and cannot be cancelled now.")
        split_sessions.pop(user_id, None)
    await safe_edit(callback.message, "❌ Split ZIP session cancelled.")


@Client.on_message(filters.document & filters.private)
async def handle_zip(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    file_name = (message.document.file_name or "").strip()
    file_size = message.document.file_size or 0

    if config.MAX_FILE_SIZE_MB > 0 and file_size > config.MAX_FILE_SIZE_MB * 1024 * 1024:
        return await message.reply(f"❌ File `{file_name}` exceeds the maximum allowed size of {config.MAX_FILE_SIZE_MB} MB.")

    lock = _get_user_lock(user_id)
    split_reply_text = None
    handle_single_zip = False

    async with lock:
        session = split_sessions.get(user_id)
        if session is not None:
            if session.get("processing"):
                return await message.reply("⏳ Your split ZIP is currently being processed. Please wait until it finishes.")

            if not await database.is_user_premium(user_id):
                split_sessions.pop(user_id, None)
                return await message.reply(PREMIUM_ONLY_SPLIT_MSG)

            meta = parse_split_zip_filename(file_name, allow_generic_numeric=True)
            if meta is None and file_name.lower().endswith(".zip"):
                meta = parse_volume_final_zip(file_name)

            if meta is None:
                return await message.reply(
                    "❌ Unsupported split part filename.\n"
                    "Send `.zip.001`/`.zip.002`, `.z01`+`.zip`, or `.zip.part1`, or use `/cancel` to exit split mode."
                )

            if session["mode"] is None:
                session["mode"] = meta["mode"]
                session["base"] = meta["base"]
            elif meta["mode"] != session["mode"] or meta["base"].lower() != session["base"].lower():
                return await message.reply(
                    f"⚠️ `{file_name}` belongs to a different archive (`{meta['base']}`).\n"
                    f"Current session is for `{session['base']}`. Finish or `/cancel` it first."
                )

            part_key = "final_zip" if meta["is_final_zip"] else f"part:{meta['part_num']}"
            replaced = part_key in session["parts"]
            session["parts"][part_key] = {
                "message": message,
                "filename": file_name,
                "size": file_size,
                "meta": meta,
            }
            header = "♻️ **Part Updated in Split ZIP Queue**" if replaced else "📦 **Part Added to Split ZIP Queue**"
            split_reply_text = _format_session_status(session, header=header)
        else:
            split_meta = parse_split_zip_filename(file_name)
            if split_meta is not None:
                if not await database.is_user_premium(user_id):
                    return await message.reply(PREMIUM_ONLY_SPLIT_MSG)

                session = {
                    "mode": split_meta["mode"],
                    "base": split_meta["base"],
                    "parts": {
                        f"part:{split_meta['part_num']}": {
                            "message": message,
                            "filename": file_name,
                            "size": file_size,
                            "meta": split_meta,
                        }
                    },
                    "processing": False,
                }
                split_sessions[user_id] = session
                split_reply_text = _format_session_status(
                    session,
                    header="📦 **Split ZIP Mode Auto-Started (Premium)**",
                )
            elif not file_name.lower().endswith(".zip"):
                return await message.reply(
                    "❌ Please send a valid `.zip` file.\n\n"
                    "💎 Premium users can also extract split ZIP files (`.zip.001`, `.z01` + `.zip`) via `/split`."
                )
            else:
                handle_single_zip = True

    if split_reply_text is not None:
        return await run_with_floodwait(message.reply, split_reply_text, reply_markup=split_session_menu())

    if not handle_single_zip:
        return

    # Check Limits
    if not await _check_and_reserve_quota(user_id, message):
        return

    status_msg = await run_with_floodwait(message.reply, "⏳ Downloading your ZIP file...")

    job_id = str(uuid.uuid4())
    zip_path = os.path.join("downloads", f"{job_id}.zip")
    extract_path = os.path.join("temp", job_id)
    extraction_succeeded = False

    try:
        # 1. Download
        start_time = time.time()
        downloaded_path = await client.download_media(
            message,
            file_name=zip_path,
            progress=progress_for_pyrogram,
            progress_args=("⬇️ Downloading...", status_msg, start_time)
        )
        if not downloaded_path or not os.path.exists(zip_path):
            raise RuntimeError("Failed to download the ZIP file.")

        # 2. Extract
        await safe_edit(status_msg, "🗜 Extracting archive. This may take a moment...")
        await extract_zip(zip_path, extract_path)
        extraction_succeeded = True

        # 3. Upload Media
        await safe_edit(status_msg, "📤 Scanning and uploading media files...")
        total_found, uploaded = await scan_and_upload(client, message, extract_path)

        if total_found == 0:
            await safe_edit(status_msg, "⚠️ Extraction complete, but no supported media files were found inside.")
        else:
            await safe_edit(status_msg, f"✅ **Process Completed!**\nFound: {total_found}\nSuccessfully Uploaded: {uploaded}")

    except (zipfile.BadZipFile, NotImplementedError) as e:
        if not extraction_succeeded:
            await database.refund_quota(user_id)
        await safe_edit(
            status_msg,
            f"❌ Failed to extract ZIP archive:\n`{str(e)}`\n\n"
            "💡 If this is the final `.zip` part of a split archive (`.z01`, `.z02`, `.zip`), "
            "run `/split` first (Premium feature) and send all parts together."
        )
    except Exception as e:
        if not extraction_succeeded:
            await database.refund_quota(user_id)
        await safe_edit(status_msg, f"❌ An error occurred during processing:\n`{str(e)}`")
    finally:
        # Cleanup temp files securely
        clean_up(zip_path)
        clean_up(extract_path)
