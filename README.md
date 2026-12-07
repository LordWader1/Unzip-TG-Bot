# Advanced Telegram ZIP Extractor & Media Uploader Bot

A highly efficient Telegram bot that downloads ZIP archives, recursively extracts them in a secure sandbox, detects media files (Video, Audio, Images, Documents), and automatically uploads them back to the user.

## Features
- **High File Limits:** Built with Pyrogram, supporting Telegram's 2GB file limitations.
- **Progress Tracking:** Real-time upload and download progress bars.
- **Security:** Path traversal protection and automatic temp file cleanup.
- **Membership Tier:** Free (limited extractions per day) and Premium (unlimited/custom).
- **Admin Panel:** Inline UI and commands for stats, premium assignments, and global broadcasting.

## Deployment on Heroku

1. **Fork/Clone** this repository to your GitHub account.
2. Go to [Heroku](https://dashboard.heroku.com/), create a new app.
3. In the **Deploy** tab, connect your GitHub repository.
4. Go to **Settings > Reveal Config Vars** and add the variables below.
5. In the **Resources** tab, turn off `web` and turn on `worker`.
6. Click **Deploy Branch** in the Deploy tab.

### Required Environment Variables
| Variable | Description |
|---|---|
| `API_ID` | Telegram API ID (get from my.telegram.org) |
| `API_HASH` | Telegram API Hash (get from my.telegram.org) |
| `BOT_TOKEN` | Bot Token from @BotFather |
| `MONGO_URI` | MongoDB Connection String (from MongoDB Atlas) |
| `DATABASE_NAME` | Name of your MongoDB Database (default: zipextractor) |
| `ADMIN_IDS` | Comma-separated list of Admin Telegram IDs (e.g. 12345,67890) |
| `FREE_DAILY_LIMIT` | ZIP limit for normal users (Default: 3) |
| `PREMIUM_DAILY_LIMIT` | ZIP limit for premium. Set to `0` for unlimited (Default: 0) |
| `TIMEZONE` | Timezone for midnight quota resets (Default: Asia/Kolkata) |

### Setup Database
1. Go to [MongoDB Atlas](https://www.mongodb.com/cloud/atlas).
2. Create a Free Cluster.
3. Go to Database Access, create a user and password.
4. Go to Network Access, allow access from anywhere (`0.0.0.0/0`).
5. Copy the connection string into the `MONGO_URI` Heroku variable.
