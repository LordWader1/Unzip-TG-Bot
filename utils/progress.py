import time
import math
from utils.helpers import format_bytes

async def progress_for_pyrogram(current, total, ud_type, message, start):
    if total <= 0 or current <= 0:
        return
    now = time.time()
    diff = max(now - start, 0.001)
    if round(diff % 10.00) == 0 or current == total:
        percentage = min(current * 100 / total, 100.0)
        speed = current / diff
        time_to_completion_sec = max(0.0, (total - current) / speed) if speed > 0 else 0.0

        filled = math.floor(percentage / 5)
        progress = "[{0}{1}] \n".format(
            "█" * filled,
            "░" * (20 - filled)
        )

        eta_str = time.strftime('%H:%M:%S', time.gmtime(min(time_to_completion_sec, 86399)))
        tmp = progress + "{0} of {1}\nSpeed: {2}/s\nETA: {3}\n".format(
            format_bytes(current), format_bytes(total),
            format_bytes(speed),
            eta_str
        )
        
        try:
            await message.edit(text=f"**{ud_type}**\n\n{tmp}")
        except Exception:
            pass
