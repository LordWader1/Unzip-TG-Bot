# 📦 Unzip-TG-Bot

An asynchronous Telegram bot built with **Pyrogram** and **MongoDB** that downloads `.zip` and multi-part split ZIP archives, safely extracts them, and uploads supported media files directly back to the user.

---

## ✨ Features

- **Single & Split ZIP Extraction**
  - Standard `.zip` archives for all users.
  - **Premium Split ZIP Mode:** Supports `.zip.001`/`.zip.002`, `.z01` + `.zip` (with ZIP64 & Central Directory offset rewriting), `.zip.part1`/`.zip.part2`, and raw `.001` parts inside `/split`.
- **Automatic Media Detection & Upload**
  - **Videos:** `.mp4`, `.mkv`, `.avi`, `.mov`, `.webm`
  - **Audio:** `.mp3`, `.m4a`, `.aac`, `.wav`, `.flac`, `.ogg`
  - **Images:** `.jpg`, `.jpeg`, `.png`, `.webp`
  - **Animations:** `.gif`
  - **Documents:** `.pdf`, `.epub`, `.txt`
- **Membership & Daily Quota System**
  - Free and Premium tiers tracked in MongoDB with timezone-aware midnight resets.
  - Atomic quota reservation and automatic quota refunds if a download or extraction fails.
- **Security & Stability**
  - Path traversal (Zip Slip) protection and configurable `MAX_EXTRACT_SIZE_MB` limit against zip bombs.
  - Automatic cleanup of `downloads/` and `temp/` directories after every job.
  - Throttled progress bars, Telegram `FloodWait` retry handling, and `0`-byte / `>2000 MB` file upload guards.
- **Admin Tools**
  - Inline `/admin` dashboard with active user/premium statistics, `/addpremium`, and text/media `/broadcast`.

---

## 🤖 Bot Commands

### User Commands
| Command | Description |
|---|---|
| `/start`, `/help` | Show welcome message and main menu |
| `/split`, `/splitzip` | Start a split ZIP upload session *(Premium)* |
| `/extract`, `/done` | Merge and extract queued split ZIP parts |
| `/cancel` | Cancel the current split ZIP session |

### Admin Commands
| Command | Description |
|---|---|
| `/admin` | Open the inline Admin Panel |
| `/addpremium <user_id> [days]` | Grant premium access (defaults to `PREMIUM_DEFAULT_DAYS`) |
| `/broadcast <message>` | Broadcast text to all users, or reply to any message with `/broadcast` |

---

## 📁 Project Structure

```text
.
├── bot.py                     # Entry point & Pyrogram client startup
├── config.py                  # Environment loading & startup validation
├── database.py                # Async MongoDB (Motor) user, quota & premium logic
├── handlers/
│   ├── admin.py               # /admin, /addpremium, /broadcast & admin callbacks
│   ├── commands.py            # /start, /help, profile & premium info menus
│   └── zip_handler.py         # Single ZIP & split ZIP session handling
├── keyboards/
│   └── menus.py               # Inline keyboard layouts
├── services/
│   ├── media_uploader.py      # Extracted file scanning & Telegram upload dispatch
│   └── zip_extractor.py       # Safe ZIP extraction & multi-volume ZIP merging
├── utils/
│   ├── helpers.py             # Byte formatting, cleanup, FloodWait & edit helpers
│   └── progress.py            # Throttled Pyrogram download progress bar
├── .dockerignore              # Docker build exclusions
├── .env.example               # Example environment configuration
├── Dockerfile                 # Docker image definition (Python 3.10.13-slim)
├── heroku.yml                 # Heroku Container Stack manifest (worker)
├── Procfile                   # Heroku Python buildpack worker definition
├── requirements.txt           # Python dependencies
└── runtime.txt                # Python runtime version (3.10.13)
```

---

## ⚙️ Environment Variables

Copy `.env.example` to `.env` (for local runs) or configure these in your hosting dashboard:

| Variable | Required | Default | Description |
|---|---|---|---|
| `API_ID` | Yes | — | Telegram API ID from [my.telegram.org](https://my.telegram.org) |
| `API_HASH` | Yes | — | Telegram API Hash from [my.telegram.org](https://my.telegram.org) |
| `BOT_TOKEN` | Yes | — | Bot token from [@BotFather](https://t.me/BotFather) |
| `MONGO_URI` | Yes | — | MongoDB connection string |
| `DATABASE_NAME` | No | `zipextractor` | MongoDB database name |
| `ADMIN_IDS` | No | `""` | Comma-separated Telegram user IDs for admins |
| `MAX_FILE_SIZE_MB` | No | `2000` | Max accepted upload/part size in MB (`0` = unlimited) |
| `MAX_EXTRACT_SIZE_MB` | No | `4096` | Max total uncompressed archive size in MB (`0` = unlimited) |
| `FREE_DAILY_LIMIT` | No | `3` | Daily extraction limit for free users |
| `PREMIUM_DAILY_LIMIT` | No | `0` | Daily limit for premium users (`0` = unlimited) |
| `PREMIUM_DEFAULT_DAYS` | No | `30` | Default duration when `/addpremium` omits `[days]` |
| `TIMEZONE` | No | `Asia/Kolkata` | Timezone for daily quota resets and expiry dates |

---

## 🚀 Setup & Deployment

### 1. Prepare MongoDB Atlas
1. Create a free cluster on [MongoDB Atlas](https://www.mongodb.com/cloud/atlas).
2. Under **Database Access**, create a database user and password.
3. Under **Network Access**, allow access (e.g., `0.0.0.0/0` for cloud workers).
4. Copy the connection string into `MONGO_URI`.

### 2. Run Locally (Python 3.10+)
```bash
git clone https://github.com/LordWader1/Unzip-TG-Bot.git
cd Unzip-TG-Bot
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your credentials
python bot.py
```

### 3. Deploy on Heroku (Docker / Google Colab Container Deploy)
```bash
!git clone https://github.com/LordWader1/Unzip-TG-Bot.git
%cd Unzip-TG-Bot
!heroku login -i
!heroku stack:set container -a YOUR_APP_NAME
!heroku git:remote -a YOUR_APP_NAME
!git push heroku main
!heroku ps:scale worker=1 -a YOUR_APP_NAME
```
*(Or push directly via `heroku container:push worker -a YOUR_APP_NAME` followed by `heroku container:release worker -a YOUR_APP_NAME`, and configure the required Config Vars in Heroku Settings.)*

### 4. Deploy on Heroku (GitHub Integration / Python Buildpack)
1. Fork or connect `LordWader1/Unzip-TG-Bot` in your [Heroku Dashboard](https://dashboard.heroku.com/).
2. Go to **Settings → Reveal Config Vars** and set the required environment variables above.
3. Deploy the `main` branch from the **Deploy** tab.
4. Go to the **Resources** tab, disable `web` (if present), and enable the `worker` dyno (`worker: python bot.py`).
