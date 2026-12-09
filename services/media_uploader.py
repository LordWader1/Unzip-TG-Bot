import asyncio
import os
from pyrogram import Client
from pyrogram.types import Message
from utils.helpers import format_bytes, run_with_floodwait

MAX_TELEGRAM_UPLOAD_BYTES = 2000 * 1024 * 1024

SUPPORTED_MEDIA = {
    'video': ['.mp4', '.mkv', '.avi', '.mov', '.webm'],
    'audio': ['.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg'],
    'image': ['.jpg', '.jpeg', '.png', '.webp'],
    'animation': ['.gif'],
    'document': ['.pdf', '.epub', '.txt']
}

_UPLOAD_DISPATCH = {
    'video': ('send_video', 'video'),
    'audio': ('send_audio', 'audio'),
    'image': ('send_photo', 'photo'),
    'animation': ('send_animation', 'animation'),
    'document': ('send_document', 'document'),
}


def get_file_type(ext: str):
    ext = ext.lower()
    for f_type, extensions in SUPPORTED_MEDIA.items():
        if ext in extensions:
            return f_type
    return None


def _safe_caption(filename: str) -> str:
    return filename if len(filename) <= 1024 else f"{filename[:1021]}..."


async def scan_and_upload(app: Client, message: Message, directory: str):
    uploaded = 0
    total_found = 0

    for root, dirs, files in os.walk(directory):
        dirs.sort()
        files.sort()
        for file in files:
            ext = os.path.splitext(file)[1]
            f_type = get_file_type(ext)
            if not f_type:
                continue

            total_found += 1
            file_path = os.path.join(root, file)
            file_size = os.path.getsize(file_path)

            if file_size == 0:
                await run_with_floodwait(message.reply, f"⚠️ Skipped empty file `{file}` (0 B).")
                continue

            if file_size > MAX_TELEGRAM_UPLOAD_BYTES:
                await run_with_floodwait(
                    message.reply,
                    f"⚠️ Skipped `{file}` ({format_bytes(file_size)}): exceeds Telegram's 2000 MB upload limit.",
                )
                continue

            status_msg = None
            try:
                status_msg = await run_with_floodwait(message.reply, f"Uploading: `{file}`...")
                method_name, media_kwarg = _UPLOAD_DISPATCH[f_type]
                sender = getattr(app, method_name)
                await run_with_floodwait(
                    sender,
                    message.chat.id,
                    caption=_safe_caption(file),
                    **{media_kwarg: file_path},
                )
                try:
                    await run_with_floodwait(status_msg.delete)
                except Exception:
                    pass
                uploaded += 1
                await asyncio.sleep(0.3)
            except Exception as e:
                if status_msg is not None:
                    try:
                        await status_msg.delete()
                    except Exception:
                        pass
                await run_with_floodwait(message.reply, f"❌ Failed to upload `{file}`: {str(e)}")

    return total_found, uploaded
