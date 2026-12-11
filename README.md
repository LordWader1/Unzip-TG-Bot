<div align="center">

<img src="./assets/banner.svg" width="100%" alt="Telegram ZIP Extractor & Media Bot Banner" />

<br /><br />

<p>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" /></a>
  <a href="https://docs.pyrogram.org/"><img src="https://img.shields.io/badge/Pyrogram-2.0%2B-FF6C37?style=for-the-badge&logo=telegram&logoColor=white" alt="Pyrogram" /></a>
  <a href="https://www.mongodb.com/"><img src="https://img.shields.io/badge/MongoDB-Atlas-47A248?style=for-the-badge&logo=mongodb&logoColor=white" alt="MongoDB" /></a>
  <a href="#-deployment--database-setup"><img src="https://img.shields.io/badge/Heroku-Ready-430098?style=for-the-badge&logo=heroku&logoColor=white" alt="Heroku" /></a>
</p>

<p>
  <a href="#-architecture--features"><b>Features</b></a> &nbsp;•&nbsp;
  <a href="#-admin-control-suite"><b>Admin Panel</b></a> &nbsp;•&nbsp;
  <a href="#-deployment--database-setup"><b>Deploy</b></a> &nbsp;•&nbsp;
  <a href="#-environment-variables"><b>Configuration</b></a>
</p>

</div>

<br />

<table>
  <tr>
    <td width="100%">
      <h3>📖 Overview</h3>
      <p>
        A high-throughput Telegram bot built with <b>Pyrogram</b> and <b>MongoDB</b> that downloads ZIP archives up to <b>2 GB</b>, recursively unpacks nested directories inside an isolated sandbox, classifies media files (<b>Video, Audio, Images, Documents</b>), and uploads them directly back to the user with live progress tracking.
      </p>
    </td>
  </tr>
</table>

<br />

## ✨ Architecture & Features

<table>
  <tr>
    <td width="50%" valign="top">
      <h4>⚡ High-Speed Extraction Engine</h4>
      <ul>
        <li><b>2 GB File Support:</b> Powered by MTProto (Pyrogram) to bypass standard 50 MB Bot API restrictions.</li>
        <li><b>Recursive Media Detection:</b> Scans nested folders and routes Videos, Audio, Images, and Documents as native Telegram media.</li>
        <li><b>Real-Time Telemetry:</b> Live progress bars displaying transfer percentage, speed, and ETA.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h4>🛡️ Security & Tiered Quotas</h4>
      <ul>
        <li><b>Sandboxed Unpacking:</b> Built-in path traversal (<code>Zip Slip</code>) protection with automatic temporary storage cleanup.</li>
        <li><b>Free Tier Controls:</b> Customizable daily archive limits, max file size caps, and task cooldown timers.</li>
        <li><b>Premium Tier Access:</b> Custom or unlimited daily quotas with zero cooldown restrictions.</li>
      </ul>
    </td>
  </tr>
</table>

<br />

## 🛠️ Admin Control Suite

Control every operational parameter inside Telegram via the interactive <code>/admin</code> inline dashboard:

<table>
  <thead>
    <tr>
      <th align="left" width="28%">Module</th>
      <th align="left" width="72%">Capabilities</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><b>📊 Stats &amp; Premium</b></td>
      <td>Inspect live user and archive metrics, grant or revoke premium memberships, and set default subscription days.</td>
    </tr>
    <tr>
      <td><b>🎚️ Free User Quotas</b></td>
      <td>Apply presets, set custom daily ZIP limits, disable free access, adjust max MB size, or reset daily quotas on demand.</td>
    </tr>
    <tr>
      <td><b>📢 Force Subscribe</b></td>
      <td>Toggle mandatory channel membership via <code>@username</code>, channel ID (<code>-100...</code>), or forwarded post, with private invite link support.</td>
    </tr>
    <tr>
      <td><b>⏳ Auto-Delete &amp; Timers</b></td>
      <td>Automatically delete delivered files after a set delay (persisted across restarts) and tune free-user cooldown durations.</td>
    </tr>
    <tr>
      <td><b>📣 Rich Broadcast</b></td>
      <td>Deliver text or media announcements to all registered users through <code>/broadcast</code> or the interactive admin panel.</td>
    </tr>
  </tbody>
</table>

<br />

## 🤖 Command Reference

<div align="center">

| Command | Role | Functionality |
| :--- | :---: | :--- |
| <code>/start</code> | <code>User</code> | Start the bot and check active tier, daily quota, and limits |
| <code>/admin</code> | <code>Admin</code> | Launch the interactive inline management panel |
| <code>/broadcast</code> | <code>Admin</code> | Send a text or media broadcast to all bot users |
| <code>/addpremium</code> | <code>Admin</code> | Grant premium status to a specific user ID |

</div>

<br />

## 🚀 Deployment & Database Setup

<details open>
  <summary><b>1. Configure MongoDB Atlas (Required)</b></summary>
  <br />
  <ol>
    <li>Sign in to <a href="https://www.mongodb.com/cloud/atlas">MongoDB Atlas</a> and deploy a <b>Free Shared Cluster</b>.</li>
    <li>Open <b>Database Access</b> and create a database user with read/write privileges.</li>
    <li>Open <b>Network Access</b>, click <b>Add IP Address</b>, and allow access from anywhere (<code>0.0.0.0/0</code>).</li>
    <li>Click <b>Connect → Drivers</b>, copy your connection string, and save it for <code>MONGO_URI</code>.</li>
  </ol>
</details>

<details open>
  <summary><b>2. Deploy on Heroku</b></summary>
  <br />
  <ol>
    <li><b>Fork or Clone</b> this repository to your GitHub account.</li>
    <li>Open the <a href="https://dashboard.heroku.com/">Heroku Dashboard</a> and select <b>New → Create new app</b>.</li>
    <li>Under the <b>Deploy</b> tab, connect your GitHub repository.</li>
    <li>Navigate to <b>Settings → Reveal Config Vars</b> and enter all required variables below.</li>
    <li>Go to the <b>Resources</b> tab, turn <b>OFF</b> <code>web</code> and turn <b>ON</b> <code>worker</code>.</li>
    <li>Return to the <b>Deploy</b> tab and click <b>Deploy Branch</b>.</li>
  </ol>
</details>

<br />

## ⚙️ Environment Variables

### 🔑 Required Credentials

<table>
  <thead>
    <tr>
      <th align="left">Variable</th>
      <th align="left">Description</th>
      <th align="left">Example</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>API_ID</code></td>
      <td>Telegram API ID from <a href="https://my.telegram.org">my.telegram.org</a></td>
      <td><code>12345678</code></td>
    </tr>
    <tr>
      <td><code>API_HASH</code></td>
      <td>Telegram API Hash from <a href="https://my.telegram.org">my.telegram.org</a></td>
      <td><code>0123456789abcdef...</code></td>
    </tr>
    <tr>
      <td><code>BOT_TOKEN</code></td>
      <td>Bot token generated via <a href="https://t.me/BotFather">@BotFather</a></td>
      <td><code>123456:ABC-DEF...</code></td>
    </tr>
    <tr>
      <td><code>MONGO_URI</code></td>
      <td>MongoDB Atlas connection string</td>
      <td><code>mongodb+srv://user:pass@cluster...</code></td>
    </tr>
    <tr>
      <td><code>ADMIN_IDS</code></td>
      <td>Comma-separated Telegram user IDs for administrators</td>
      <td><code>123456789,987654321</code></td>
    </tr>
  </tbody>
</table>

<details>
  <summary><b>🎛️ Click to Expand Optional Configuration Variables (14 Variables)</b></summary>
  <br />
  <table>
    <thead>
      <tr>
        <th align="left">Variable</th>
        <th align="left">Description</th>
        <th align="left">Default</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><code>DATABASE_NAME</code></td>
        <td>MongoDB database name</td>
        <td><code>zipextractor</code></td>
      </tr>
      <tr>
        <td><code>OWNER_USERNAME</code></td>
        <td>Bot owner Telegram username</td>
        <td><code>@Im_MrDoom</code></td>
      </tr>
      <tr>
        <td><code>CHANNEL_USERNAME</code></td>
        <td>Official updates channel username</td>
        <td><code>@Doom_bots</code></td>
      </tr>
      <tr>
        <td><code>MAX_FILE_SIZE_MB</code></td>
        <td>Default maximum ZIP file size in MB</td>
        <td><code>2000</code></td>
      </tr>
      <tr>
        <td><code>FREE_DAILY_LIMIT</code></td>
        <td>Daily ZIP limit for free users (<code>0</code> = disabled, <code>-1</code> = unlimited)</td>
        <td><code>3</code></td>
      </tr>
      <tr>
        <td><code>FREE_COOLDOWN_SECONDS</code></td>
        <td>Cooldown in seconds between ZIPs for free users</td>
        <td><code>0</code></td>
      </tr>
      <tr>
        <td><code>PREMIUM_DAILY_LIMIT</code></td>
        <td>Daily ZIP limit for premium users (<code>0</code> = unlimited)</td>
        <td><code>0</code></td>
      </tr>
      <tr>
        <td><code>PREMIUM_DEFAULT_DAYS</code></td>
        <td>Default duration in days for <code>/addpremium</code></td>
        <td><code>30</code></td>
      </tr>
      <tr>
        <td><code>TIMEZONE</code></td>
        <td>Timezone used for midnight quota resets</td>
        <td><code>Asia/Kolkata</code></td>
      </tr>
      <tr>
        <td><code>FORCE_SUB_ENABLED</code></td>
        <td>Initial Force Subscribe toggle (<code>true</code> / <code>false</code>)</td>
        <td><code>false</code></td>
      </tr>
      <tr>
        <td><code>FORCE_SUB_CHANNEL</code></td>
        <td>Target channel <code>@username</code> or <code>-100...</code> ID</td>
        <td>—</td>
      </tr>
      <tr>
        <td><code>FORCE_SUB_INVITE_LINK</code></td>
        <td>Custom invite link for private Force Subscribe channels</td>
        <td>—</td>
      </tr>
      <tr>
        <td><code>AUTO_DELETE_ENABLED</code></td>
        <td>Initial Auto-Delete toggle (<code>true</code> / <code>false</code>)</td>
        <td><code>false</code></td>
      </tr>
      <tr>
        <td><code>AUTO_DELETE_TIME</code></td>
        <td>Delay in seconds before uploaded media is auto-deleted</td>
        <td><code>300</code></td>
      </tr>
    </tbody>
  </table>
</details>

<hr />

<div align="center">
  <p>
    Built &amp; Maintained by <a href="https://t.me/Im_MrDoom"><b>@Im_MrDoom</b></a> &nbsp;•&nbsp; Official Updates at <a href="https://t.me/Doom_bots"><b>@Doom_bots</b></a>
  </p>
</div>
