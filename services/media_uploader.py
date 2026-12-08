import os
from pyrogram import Client
from pyrogram.types import Message

SUPPORTED_MEDIA = {
    'video': ['.mp4', '.mkv', '.avi', '.mov', '.webm'],
    'audio': ['.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg'],
    'image': ['.jpg', '.jpeg', '.png', '.webp', '.gif'],
    'document': ['.pdf', '.epub', '.txt']
}

def get_file_type(ext: str):
    ext = ext.lower()
    for f_type, extensions in SUPPORTED_MEDIA.items():
        if ext in extensions:
            return f_type
    return None

async def scan_and_upload(app: Client, message: Message, directory: str):
    uploaded = 0
    total_found = 0
    
    for root, dirs, files in os.walk(directory):
        for file in files:
            ext = os.path.splitext(file)[1]
            f_type = get_file_type(ext)
            if f_type:
                total_found += 1
                file_path = os.path.join(root, file)
                try:
                    status_msg = await message.reply(f"Uploading: `{file}`...")
                    if f_type == 'video':
                        await app.send_video(message.chat.id, video=file_path, caption=file)
                    elif f_type == 'audio':
                        await app.send_audio(message.chat.id, audio=file_path, caption=file)
                    elif f_type == 'image':
                        await app.send_photo(message.chat.id, photo=file_path, caption=file)
                    else:
                        await app.send_document(message.chat.id, document=file_path, caption=file)
                    
                    await status_msg.delete()
                    uploaded += 1
                except Exception as e:
                    await message.reply(f"❌ Failed to upload `{file}`: {str(e)}")
                    
    return total_found, uploaded
