# 🎮 Minecraft Username Checker — Discord Bot

## Commands

| Command | What it does |
|---|---|
| `?usercheck Notch` | Checks if the username **Notch** is taken |
| `?usercheck letters 4` | Scans random 4-letter usernames, reports available ones |
| `?usercheck letters 2 4` | Scans 2, 3, and 4-letter usernames |
| `?help` | Shows command list |

---

## Setup (5 steps)

### 1. Create a Discord Bot
1. Go to https://discord.com/developers/applications
2. Click **New Application** → give it a name
3. Go to **Bot** → click **Add Bot**
4. Under **Privileged Gateway Intents** → enable **Message Content Intent**
5. Click **Reset Token** and copy your token

### 2. Invite the bot to your server
1. Go to **OAuth2 → URL Generator**
2. Tick `bot` under Scopes
3. Tick these permissions: **Send Messages**, **Read Message History**, **Embed Links**
4. Open the generated URL and add the bot to your server

### 3. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 4. Set your bot token
**Windows (PowerShell):**
```powershell
$env:DISCORD_TOKEN = "your-token-here"
```

**Mac / Linux:**
```bash
export DISCORD_TOKEN="your-token-here"
```

> Or create a `.env` file and use `python-dotenv` — see optional section below.

### 5. Run the bot
```bash
python bot.py
```

---

## Optional: use a .env file
Install dotenv:
```bash
pip install python-dotenv
```

Create `.env`:
```
DISCORD_TOKEN=your-token-here
```

Add this at the top of `bot.py`, right before `bot.run(token)`:
```python
from dotenv import load_dotenv
load_dotenv()
```

---

## Notes
- Minecraft usernames are **3–16 characters**: letters, numbers, underscores only.
- The bot respects Mojang's rate limits (~1 request/sec), so scanning takes time.
- `?usercheck letters` checks up to **200 random names** per length and stops after finding **10 available** ones. You can change `SCAN_SAMPLE` and `MAX_RESULTS` at the top of `bot.py`.
