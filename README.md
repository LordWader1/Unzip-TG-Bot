# Advanced Telegram ZIP Extractor & Media Uploader Bot

A highly efficient Telegram bot that downloads ZIP archives, recursively extracts them in a secure sandbox, detects media files (Video, Audio, Images, Documents), and automatically uploads them back to the user.

## Features
- **High File Limits:** Built with Pyrogram, supporting Telegram's 2GB file limitations.
- **Progress Tracking:** Real-time upload and download progress bars.
- **Security:** Path traversal protection and automatic temp file cleanup.
- **Membership Tier:** Free (configurable daily limits, file size limit, and cooldown) and Premium (unlimited/custom).
- **Admin Panel (`/admin`):**
  - **Bot Stats & Premium Management:** View user/ZIP stats, add/remove premium users, and customize default premium duration.
  - **Free User Limits:** Dynamically manage free daily ZIP limits (presets, custom, disable, unlimited), max file size (MB), and reset today's free quotas.
  - **Force Subscribe:** Enable/disable channel subscription requirement, set channel (`@username`, ID, or forwarded post), and configure custom invite links.
  - **Auto-Delete Files:** Enable/disable automatic deletion of uploaded media messages after a configurable delay (persisted across restarts).
  - **Time Limits Management:** Configure auto-delete delay, free user cooldown time between ZIPs, and default premium duration.
  - **Broadcast:** Interactive broadcast (supports text and media) or `/broadcast` command.

## Deployment on Heroku

1. **Fork/Clone** this repository to your GitHub account.
2. Go to [Heroku](https://dashboard.heroku.com/), create a new app.
3. In the **Deploy** tab, connect your GitHub repository.
4. Go to **Settings > Reveal Config Vars** and add the variables below.
5. In the **Resources** tab, turn off `web` and turn on `worker`.
6. Click **Deploy Branch** in the Deploy tab.

### Required & Optional Environment Variables
| Variable | Description |
|---|---|
| `API_ID` | Telegram API ID (get from my.telegram.org) |
| `API_HASH` | Telegram API Hash (get from my.telegram.org) |
| `BOT_TOKEN` | Bot Token from @BotFather |
| `MONGO_URI` | MongoDB Connection String (from MongoDB Atlas) |
| `DATABASE_NAME` | Name of your MongoDB Database (default: zipextractor) |
| `ADMIN_IDS` | Comma-separated list of Admin Telegram IDs (e.g. 12345,67890) |
| `OWNER_USERNAME` | Owner Telegram username (Default: @Im_MrDoom) |
| `CHANNEL_USERNAME` | Official Updates Channel username (Default: @Doom_bots) |
| `MAX_FILE_SIZE_MB` | Default max ZIP size in MB (Default: 2000) |
| `FREE_DAILY_LIMIT` | Default ZIP limit for free users (`0` = disabled, `-1` = unlimited, Default: 3) |
| `FREE_COOLDOWN_SECONDS` | Default cooldown in seconds for free users (Default: 0) |
| `PREMIUM_DAILY_LIMIT` | ZIP limit for premium. Set to `0` for unlimited (Default: 0) |
| `PREMIUM_DEFAULT_DAYS` | Default days for `/addpremium` (Default: 30) |
| `TIMEZONE` | Timezone for midnight quota resets (Default: Asia/Kolkata) |
| `FORCE_SUB_ENABLED` | Initial Force Subscribe toggle (`true`/`false`, Default: false) |
| `FORCE_SUB_CHANNEL` | Initial Force Subscribe channel `@username` or `-100...` ID |
| `FORCE_SUB_INVITE_LINK` | Optional custom invite link for private channels |
| `AUTO_DELETE_ENABLED` | Initial Auto-Delete toggle (`true`/`false`, Default: false) |
| `AUTO_DELETE_TIME` | Initial Auto-Delete delay in seconds (Default: 300) |

### Setup Database
1. Go to [MongoDB Atlas](https://www.mongodb.com/cloud/atlas).
2. Create a Free Cluster.
3. Go to Database Access, create a user and password.
4. Go to Network Access, allow access from anywhere (`0.0.0.0/0`).
5. Copy the connection string into the `MONGO_URI` Heroku variable.
