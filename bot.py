from pyrogram import Client
import config
import logging
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# Ensure temp directories exist
os.makedirs("downloads", exist_ok=True)
os.makedirs("temp", exist_ok=True)

if __name__ == "__main__":
    config.validate_config()
    app = Client(
        "ZIPExtractorBot",
        api_id=config.API_ID,
        api_hash=config.API_HASH,
        bot_token=config.BOT_TOKEN,
        plugins=dict(root="handlers")
    )
    logging.info("Bot is starting...")
    app.run()
