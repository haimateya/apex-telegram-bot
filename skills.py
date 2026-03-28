"""
Apex skill prompts for Telegram slash commands.
Each command maps to a pre-built prompt injected into the agent loop.
"""

SKILL_PROMPTS = {
    "/brief": """Run my morning brief. Steps:
1. gcal_list_events — today only (days_ahead=1, days_back=0).
2. gmail_search — query "is:unread is:inbox" max_results=10.
3. wa_list_chats limit=30 — then wa_get_messages for any chat with unread messages.
4. notion_crm_query — contacts with meetings today or open high-priority next actions.

Output format (Telegram markdown):
*Morning Brief — [Day, Date]*

*Today's Schedule*
[events chronologically]

*Email — Action Required*
[only emails needing action, skip FYIs]

*WhatsApp — Needs Reply*
[only unread needing reply]

*CRM*
[open high-priority next actions]

*North Star*
[single most important thing today]

Be concise. No fluff.""",

    "/wa": """Check recent WhatsApp messages.
1. wa_list_chats limit=30.
2. For chats with unread > 0, get last 5 messages with wa_get_messages.
3. Separate: Needs Reply vs FYI.
4. Translate any non-English messages inline.
Format: [Time] *Name* → "message"
If an argument was given after /wa (e.g. a name or "1h"), filter accordingly.""",

    "/post": """Draft a LinkedIn post for me.
If a topic was provided after /post, use it. Otherwise ask: "What's the topic or angle?"
My voice: direct, confident, specific — not generic advice. Short paragraphs. Real question at end.
Patterns: Insight (hook→context→point→close), Story (hook→scene→reveal→lesson), Contrarian (convention→why wrong→truth→question).
Target 150-250 words. Max 2-3 hashtags. No emojis unless intentional.
Show the draft then offer: adjust tone / try another pattern / shorten.""",

    "/followup": """Scan my CRM for overdue follow-ups.
1. notion_crm_query max_results=50 — all contacts.
2. Identify: next_action is non-empty AND no recent activity (or clearly overdue).
3. Rank: 🔴 High priority first, then most overdue, then relationship strength.
4. For top 5-10, draft a specific outreach message. If phone exists → WhatsApp. Otherwise → email.
   Each message: 3-5 sentences, references specific context, clear low-friction ask.
Present for approval. Do NOT send anything without explicit confirmation.
Format per contact: *Name* | Company | Last contact | Channel | Draft""",

    "/weekly": """Run the full weekly review.
1. gcal_list_events days_back=7 days_ahead=0 — all meetings with external attendees.
2. notion_crm_query — contacts where last_contact is within past 7 days + new contacts this week.
3. Build the brief:
   - Meetings this week (date, person, company, outcome)
   - New contacts added
   - Open action items ranked by priority
   - Next week's focus (top 3)
   - One pattern/insight from the week
4. Send summary to Telegram. Save full version to Notion.""",

    "/prep": """Run meeting prep for the contact named in the argument.
1. notion_crm_query for their name.
2. Search gmail for recent threads with them.
3. Output:
   - Who they are: role, company, relationship history
   - Last interaction + what was discussed
   - Open next action / what they're expecting
   - My ask for this meeting: one clear goal
   - 3 talking points
If no argument given, ask: "Who are you prepping for?" """,
}


def get_skill_prompt(text: str):
    """
    Given raw message text like '/brief' or '/post AI and leadership',
    returns (injected_prompt, original_text) or None if not a skill command.
    """
    parts = text.strip().split(None, 1)
    command = parts[0].lower()
    argument = parts[1].strip() if len(parts) > 1 else ""

    prompt = SKILL_PROMPTS.get(command)
    if prompt is None:
        return None

    if argument:
        prompt = f"Argument: {argument}\n\n{prompt}"

    return prompt, text
