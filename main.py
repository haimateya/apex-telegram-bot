"""
Apex Telegram Bot — main entry point.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import tempfile
from contextlib import asynccontextmanager

URL_RE = re.compile(r'^https?://\S+$')

from fastapi import FastAPI, Request, Response
from telegram import Bot
from telegram.constants import ChatAction

import db
from agent import run_agent
from skills import get_skill_prompt

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET")
ALLOWED_USER_ID = int(os.getenv("TELEGRAM_ALLOWED_USER_ID", "0"))
MEMORY_SYNC_SECRET = os.getenv("MEMORY_SYNC_SECRET", "")

bot = Bot(token=BOT_TOKEN)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.init_db()
    logger.info("Apex Telegram Bot started.")
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "bot": "apex"}


async def _transcribe_voice(file_id: str) -> str:
    """Download a Telegram voice file and transcribe it via OpenAI Whisper."""
    import httpx
    from openai import AsyncOpenAI

    async with httpx.AsyncClient() as http:
        resp = await http.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getFile?file_id={file_id}")
        file_path = resp.json()["result"]["file_path"]
        audio_bytes = (await http.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{file_path}")).content

    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        openai_client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        with open(tmp_path, "rb") as f:
            transcript = await openai_client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                language="en",
            )
        return transcript.text
    finally:
        os.unlink(tmp_path)


@app.post("/webhook/{secret}")
async def webhook(secret: str, request: Request):
    if secret != WEBHOOK_SECRET:
        return Response(status_code=403)

    body = await request.json()
    update_obj = body.get("message") or body.get("edited_message")
    if not update_obj:
        return Response(status_code=200)

    user_id = update_obj["from"]["id"]
    chat_id = update_obj["chat"]["id"]

    if user_id != ALLOWED_USER_ID:
        logger.warning(f"Rejected message from user_id={user_id}")
        return Response(status_code=200)

    # Voice message
    voice = update_obj.get("voice") or update_obj.get("audio")
    if voice:
        await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
        try:
            text = await _transcribe_voice(voice["file_id"])
            logger.info(f"Transcribed voice: {text[:100]}")
        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            await bot.send_message(chat_id=chat_id, text=f"Couldn't transcribe voice message: {e}")
            return Response(status_code=200)
        await bot.send_message(chat_id=chat_id, text=f"🎙 _{text}_", parse_mode="Markdown")
    elif update_obj.get("text"):
        text = update_obj["text"].strip()
    else:
        return Response(status_code=200)

    # /clear command
    if text == "/clear":
        await db.clear_history(user_id)
        await bot.send_message(chat_id=chat_id, text="Conversation history cleared.")
        return Response(status_code=200)

    # Auto-save bare URLs to Notion Saved Links
    if URL_RE.match(text):
        save_prompt = (
            f"User just pasted this link: {text}\n\n"
            "Call notion_save_link immediately — do NOT call url_extract or try to fetch the page. "
            "Derive the title from the URL path/domain. "
            "Detect source: linkedin.com→LinkedIn, instagram.com→Instagram, "
            "youtube.com/youtu.be→YouTube, twitter.com/x.com→Twitter/X, "
            "spotify.com/podcast→Podcast, github.com→Tool, notion.so→Tool, otherwise Article. "
            "Pick relevant tags from: AI, Security, GTM, Ops, VC, People, Strategy. "
            "Reply with one short confirmation line only."
        )
        await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
        asyncio.create_task(run_agent(bot, chat_id, user_id, save_prompt, display_text=text))
        return Response(status_code=200)

    # Skill commands
    skill_result = get_skill_prompt(text)
    if skill_result is not None:
        skill_prompt, original = skill_result
        await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
        asyncio.create_task(run_agent(bot, chat_id, user_id, skill_prompt, display_text=original))
        return Response(status_code=200)

    # Normal message
    await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
    asyncio.create_task(run_agent(bot, chat_id, user_id, text))
    return Response(status_code=200)


@app.post("/memory/sync")
async def memory_sync(request: Request):
    """Two-way memory sync endpoint. Used by watch_memory.py on the local machine."""
    if request.headers.get("X-Sync-Secret") != MEMORY_SYNC_SECRET:
        return Response(status_code=403)

    body = await request.json()
    action = body.get("action")
    memory_dir = os.getenv("MEMORY_PATH", "/data/memory")
    os.makedirs(memory_dir, exist_ok=True)

    if action == "push":
        filename = body.get("filename", "")
        content = body.get("content", "")
        if not filename.endswith(".md") or "/" in filename or ".." in filename:
            return {"error": "Invalid filename"}
        with open(os.path.join(memory_dir, filename), "w") as f:
            f.write(content)
        return {"status": "ok", "filename": filename}

    elif action == "pull":
        files = {}
        if os.path.isdir(memory_dir):
            for fname in os.listdir(memory_dir):
                if fname.endswith(".md"):
                    with open(os.path.join(memory_dir, fname)) as f:
                        files[fname] = f.read()
        return {"files": files}

    elif action == "list":
        hashes = {}
        if os.path.isdir(memory_dir):
            for fname in os.listdir(memory_dir):
                if fname.endswith(".md"):
                    with open(os.path.join(memory_dir, fname), "rb") as f:
                        hashes[fname] = hashlib.md5(f.read()).hexdigest()
        return {"hashes": hashes}

    return {"error": "Unknown action"}
