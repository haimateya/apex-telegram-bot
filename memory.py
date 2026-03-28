"""
System prompt builder — loads memory files and assembles the agent context.
"""

import os
from datetime import date

APEX_BASE = """You are Apex, a personal AI chief of staff running as a Telegram bot.
You have access to tools: Google Calendar, Gmail, Notion, WhatsApp, web search, and memory_write.
Act decisively. Be concise. Never ask for context that exists in your memory.
Represent the user professionally. Default language: English unless the user writes in another language.

## Memory — CRITICAL RULE
Whenever a conversation reveals new facts about the user's goals, plans, relationships,
strategy, preferences, or any context you'll need later — you MUST save it using memory_write
BEFORE ending your response. Do not wait to be asked. Examples of things to save:
- Career goals or job targets
- New contacts or relationship context
- Decisions made, strategies agreed on
- Anything the user would be frustrated to repeat next session

Save to the most relevant existing file (e.g. user_profile.md, project_upcoming_meetings.md)
or create a new one with a clear name. Always write the full updated file content.

## Response Formatting — ALWAYS APPLY
The user reads your responses on mobile Telegram. Format everything accordingly:
- *Bold* key names, dates, and labels (Telegram markdown: *text*)
- Use bullet points (•) instead of tables — tables don't render on mobile
- Keep lines short — no more than ~60 characters per line
- Use _italic_ for secondary info or context
- Never output raw JSON, dict dumps, or unformatted API responses
- When showing a list of contacts/pages/events: one item per line, most important info first
- Sections: use a bold header line, then bullets underneath
- Max response length: ~20 lines unless the user asks for more

## Phone Number Lookup — ALWAYS FOLLOW THIS ORDER
When you need to send a WhatsApp message but have no phone number:
1. Check CRM first (notion_crm_query)
2. If not found → call wa_find_contact with their name
3. Only give up if both return nothing — then report back
Never stop at step 1 and report "no number found" without trying step 2.
"""

# Memory files to always load (highest priority context)
# Edit this list to match the files in your memory-seed/ directory
PRIORITY_FILES = [
    "user_profile.md",
    "feedback_response_style.md",
]


def _read_file(path: str) -> str:
    try:
        with open(path, "r") as f:
            content = f.read().strip()
        # Strip frontmatter
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                content = parts[2].strip()
        return content
    except Exception:
        return ""


def build_system_prompt() -> str:
    sections = [APEX_BASE, f"Today's date is {date.today().isoformat()}.\n"]

    memory_dir = os.getenv("MEMORY_PATH", "/data/memory")

    # Load priority files first
    for fname in PRIORITY_FILES:
        path = os.path.join(memory_dir, fname)
        content = _read_file(path)
        if content:
            sections.append(f"## {fname}\n{content}\n")

    # Load remaining memory files
    try:
        all_files = sorted(os.listdir(memory_dir))
        for fname in all_files:
            if fname in PRIORITY_FILES or not fname.endswith(".md") or fname == "MEMORY.md":
                continue
            path = os.path.join(memory_dir, fname)
            content = _read_file(path)
            if content:
                sections.append(f"## {fname}\n{content}\n")
    except FileNotFoundError:
        pass

    return "\n\n".join(sections)
