"""WhatsApp tool implementations — calls the local HTTP bridge via Cloudflare Tunnel."""

import os
import httpx

BRIDGE_URL = os.getenv("WHATSAPP_BRIDGE_URL", "http://localhost:8766")
BRIDGE_SECRET = os.getenv("WHATSAPP_BRIDGE_SECRET", "")

HEADERS = {"X-Bridge-Secret": BRIDGE_SECRET}

WHATSAPP_TOOLS = [
    {
        "name": "wa_send",
        "description": "Send a WhatsApp message to a phone number or JID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "Phone number (e.g. 972501234567) or JID"},
                "text": {"type": "string", "description": "Message text"},
            },
            "required": ["to", "text"],
        },
    },
    {
        "name": "wa_list_chats",
        "description": "List recent WhatsApp chats.",
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Number of chats (default 20)"},
            },
        },
    },
    {
        "name": "wa_find_contact",
        "description": "Search WhatsApp chats by contact name. Use when a phone number is not in the CRM — search here to find their JID before sending.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Full or partial contact name to search for"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "wa_get_messages",
        "description": "Get recent messages from a specific WhatsApp chat.",
        "input_schema": {
            "type": "object",
            "properties": {
                "jid": {"type": "string", "description": "Chat JID or phone number"},
                "limit": {"type": "integer", "description": "Number of messages (default 20)"},
            },
            "required": ["jid"],
        },
    },
]


async def dispatch_whatsapp(name: str, input: dict) -> str:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            if name == "wa_send":
                resp = await client.post(
                    f"{BRIDGE_URL}/api/send",
                    json={"to": input["to"], "text": input["text"]},
                    headers=HEADERS,
                )
                resp.raise_for_status()
                return f"Message sent to {input['to']}."

            elif name == "wa_find_contact":
                search = input["name"].lower()
                resp = await client.get(f"{BRIDGE_URL}/api/chats?limit=200", headers=HEADERS)
                resp.raise_for_status()
                chats = resp.json().get("data", [])
                matches = [c for c in chats if search in c.get("name", "").lower()]
                if not matches:
                    return f"No WhatsApp contact found matching '{input['name']}'."
                lines = [f"- {c.get('name')} | {c['jid']}" for c in matches[:5]]
                return "\n".join(lines)

            elif name == "wa_list_chats":
                limit = input.get("limit", 20)
                resp = await client.get(f"{BRIDGE_URL}/api/chats?limit={limit}", headers=HEADERS)
                resp.raise_for_status()
                chats = resp.json().get("data", [])
                if not chats:
                    return "No chats found."
                lines = [f"- {c.get('name', c['jid'])} | {c['jid']} | unread: {c['unreadCount']}" for c in chats]
                return "\n".join(lines)

            elif name == "wa_get_messages":
                jid = input["jid"]
                limit = input.get("limit", 20)
                encoded = httpx.URL(f"{BRIDGE_URL}/api/messages/{jid}").params({"limit": limit})
                resp = await client.get(str(encoded), headers=HEADERS)
                resp.raise_for_status()
                msgs = resp.json().get("data", [])
                if not msgs:
                    return "No messages found."
                lines = []
                for m in msgs:
                    direction = "→" if m.get("fromMe") else "←"
                    lines.append(f"{direction} {m.get('text', '(media)')}")
                return "\n".join(lines)

        return f"Unknown WhatsApp tool: {name}"
    except Exception as e:
        return f"WhatsApp error: {e}"
