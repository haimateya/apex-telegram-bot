# Apex — Personal AI Chief of Staff

A Telegram bot powered by Claude that acts as your personal chief of staff. It has full access to your calendar, email, WhatsApp, Notion workspace, and the web — and remembers context across conversations.

## What It Does

- **`/brief`** — Morning brief: calendar, unread email, WhatsApp, CRM priorities, north star for the day
- **`/prep [name]`** — Meeting prep: CRM data, email history, talking points, your clear ask
- **`/followup`** — Scan CRM for overdue follow-ups, draft outreach per contact, ranked by priority
- **`/weekly`** — Full weekly review saved to Notion
- **`/post [topic]`** — Draft a LinkedIn post in your voice
- **`/wa [filter]`** — Check unread WhatsApp messages
- **`/clear`** — Wipe conversation history
- **Paste any URL** → auto-saved to your Notion Saved Links database (title, source, tags inferred)
- **Send a voice message** → transcribed via Whisper, then processed as text
- **Persistent memory** — facts, goals, relationships saved automatically across sessions

## Architecture

```
Telegram → FastAPI (Railway) → Claude Sonnet tool-use loop
                                    ↓
              Google Calendar / Gmail / Notion / WhatsApp / Web
                                    ↓
                         Persistent SQLite + Memory files
```

WhatsApp runs via a local Baileys bridge on your Mac, exposed through a Cloudflare tunnel that auto-registers its URL with Railway on every restart.

## Stack

| Component | Library |
|---|---|
| Bot framework | python-telegram-bot 21 |
| AI | Anthropic Claude Sonnet (claude-sonnet-4-6) |
| Web server | FastAPI + Uvicorn |
| Voice transcription | OpenAI Whisper |
| Web search/extract | Tavily |
| Notion | notion-client |
| Google (Calendar + Gmail) | google-api-python-client |
| WhatsApp | Baileys (Node.js bridge) |
| Database | SQLite via aiosqlite |
| Deployment | Railway (Docker) |

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/apex-telegram-bot.git
cd apex-telegram-bot
```

### 2. Create your Telegram bot

1. Message [@BotFather](https://t.me/BotFather) → `/newbot`
2. Save the bot token
3. Get your Telegram user ID from [@userinfobot](https://t.me/userinfobot)

### 3. Set up Notion

1. Create a Notion integration at [notion.so/my-integrations](https://www.notion.so/my-integrations)
2. Share your workspace pages with the integration
3. Create two databases (or use existing ones):
   - **CRM database** — with properties: Name (title), Role (rich_text), Company (rich_text), Phone (phone_number), Stage (select), Strength (select), Priority (select), Next Action (rich_text), Last Contact (date), Date Added (date)
   - **Saved Links database** — with properties: Name (title), URL (url), Source (select), Tags (multi_select), Notes (rich_text), Date Added (date)
4. Note the database IDs from the URLs: `notion.so/YOUR-DB-ID`

### 4. Set up Google OAuth

```bash
cd auth
python3 setup_oauth.py
```

This creates `google_token.json`. You'll need a Google Cloud project with Calendar and Gmail APIs enabled, and OAuth2 credentials downloaded as `credentials.json`.

Then encode it for Railway:
```bash
base64 -i google_token.json | tr -d '\n'
```

### 5. Configure environment variables

Copy `.env.example` to `.env` and fill in all values:

```bash
cp .env.example .env
```

### 6. Set up the WhatsApp bridge (optional)

The WhatsApp bridge runs locally on your Mac and exposes a Cloudflare tunnel.

```bash
# Install dependencies
brew install cloudflared node
git clone https://github.com/WhiskeySockets/Baileys whatsapp-bridge
cd whatsapp-bridge
npm install && npm run build

# Start the bridge (auto-updates Railway URL on restart)
./start_whatsapp_bridge.sh
```

To make it permanent (auto-start on login):
```bash
cp com.apex.whatsapp-bridge.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.apex.whatsapp-bridge.plist
```

### 7. Deploy to Railway

```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

Set all environment variables in the Railway dashboard or via CLI:
```bash
railway variables --set "ANTHROPIC_API_KEY=sk-ant-..."
# ... (see .env.example for full list)
```

### 8. Register the webhook

```bash
curl "https://api.telegram.org/botYOUR_BOT_TOKEN/setWebhook?url=https://YOUR_RAILWAY_URL/webhook/YOUR_WEBHOOK_SECRET"
```

### 9. Customize memory seed

Edit `memory-seed/user_profile.md` to describe yourself — role, goals, relationships, preferences. This is loaded into the bot's context on every message.

---

## Memory System

The bot uses a file-based persistent memory at `/data/memory/` on Railway. Each file is a markdown document with a YAML frontmatter block.

The bot automatically saves new context (goals, contacts, decisions) using the `memory_write` tool — without being asked.

### Bidirectional sync (Mac ↔ Railway)

Run `watch_memory.py` on your Mac to keep memory in sync:

```bash
export RAILWAY_URL=https://your-app.railway.app
export MEMORY_SYNC_SECRET=your-secret
python3 watch_memory.py
```

Local files push to Railway every 5 seconds. Railway changes pull to local every 30 seconds.

---

## Skill Commands

| Command | What it does |
|---|---|
| `/brief` | Morning brief: schedule, email, WhatsApp, CRM |
| `/wa [name/time]` | Check unread WhatsApp (filter by name or e.g. `1h`) |
| `/prep [name]` | Meeting prep for a contact |
| `/followup` | Overdue CRM follow-ups with drafted outreach |
| `/weekly` | Weekly review saved to Notion |
| `/post [topic]` | LinkedIn post draft in your voice |
| `/clear` | Clear conversation history |

---

## Project Structure

```
apex-telegram-bot/
├── main.py                    # FastAPI app, webhook, URL auto-save, voice
├── agent.py                   # Claude tool-use loop, typing keepalive
├── memory.py                  # System prompt builder, memory loader
├── skills.py                  # Slash command prompt templates
├── db.py                      # SQLite conversation history
├── tools/
│   ├── __init__.py            # Tool registry + dispatcher
│   ├── notion.py              # Notion: CRM, pages, databases, saved links
│   ├── gmail.py               # Gmail: search, read, send, draft
│   ├── google_calendar.py     # Calendar: list, create, delete, freebusy
│   ├── whatsapp.py            # WhatsApp: send, list chats, get messages
│   ├── web_search.py          # Tavily web search
│   ├── web_extract.py         # Tavily URL content extraction
│   └── memory_write.py        # Persistent memory file writer
├── memory-seed/               # Initial memory loaded on first deploy
│   ├── MEMORY.md              # Memory index
│   └── user_profile.md        # Your profile — edit before deploying
├── auth/
│   └── setup_oauth.py         # Google OAuth2 setup helper
├── watch_memory.py            # Bidirectional memory sync daemon
├── start_whatsapp_bridge.sh   # Start WhatsApp bridge + Cloudflare tunnel
├── com.apex.whatsapp-bridge.plist  # macOS LaunchAgent for bridge auto-start
├── Dockerfile
├── docker-entrypoint.sh
├── railway.toml
└── requirements.txt
```

---

## Security Notes

- The bot only responds to `TELEGRAM_ALLOWED_USER_ID` — all other users are silently rejected
- The webhook endpoint is protected by a secret path segment
- The memory sync endpoint requires `X-Sync-Secret` header
- The WhatsApp bridge requires `X-Bridge-Secret` header
- Never commit `google_token.json`, `.env`, or any credentials — they're in `.gitignore`

---

## License

MIT
