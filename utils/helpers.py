import asyncio
import os
import shutil
from pyrogram.errors import FloodWait, MessageNotModified


def format_bytes(size):
    size = max(0, float(size or 0))
    power = 2**10
    n = 0
    power_labels = {0: 'B', 1: 'KB', 2: 'MB', 3: 'GB', 4: 'TB', 5: 'PB'}
    while size >= power and n < len(power_labels) - 1:
        size /= power
        n += 1
    return f"{size:.2f} {power_labels[n]}"


def clean_up(path: str):
    if os.path.exists(path):
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                os.remove(path)
            except OSError:
                pass


async def run_with_floodwait(func, *args, max_retries: int = 3, **kwargs):
    """Execute a Pyrogram coroutine call, sleeping and retrying on FloodWait."""
    for attempt in range(max_retries + 1):
        try:
            return await func(*args, **kwargs)
        except FloodWait as e:
            if attempt >= max_retries:
                raise
            await asyncio.sleep(e.value + 1)


async def safe_edit(message, text: str, reply_markup=None):
    """Edit a message safely, handling FloodWait and ignoring MessageNotModified."""
    try:
        kwargs = {"reply_markup": reply_markup} if reply_markup is not None else {}
        return await run_with_floodwait(message.edit, text, **kwargs)
    except MessageNotModified:
        return None
