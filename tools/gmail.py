"""Gmail tool implementations."""

import base64
import os
import json
from email.mime.text import MIMEText
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

import base64 as _base64
import json as _json

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
]

_cached_creds: Credentials | None = None


def _get_credentials() -> Credentials:
    global _cached_creds

    if _cached_creds and _cached_creds.valid:
        return _cached_creds

    b64 = os.getenv("GOOGLE_TOKEN_B64")
    if b64:
        token_data = _json.loads(_base64.b64decode(b64).decode())
        creds = Credentials.from_authorized_user_info(token_data, SCOPES)
    else:
        token_path = os.getenv("GOOGLE_TOKEN_PATH", "/data/google_token.json")
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)

    if not creds.valid:
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            raise ValueError("Google credentials invalid and cannot be refreshed")

    _cached_creds = creds
    return creds


def _get_service():
    return build("gmail", "v1", credentials=_get_credentials(), cache_discovery=False)


GMAIL_TOOLS = [
    {
        "name": "gmail_search",
        "description": "Search emails in Gmail.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Gmail search query, e.g. 'from:foo@bar.com is:unread'"},
                "max_results": {"type": "integer", "description": "Max emails to return (default 10)"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "gmail_read",
        "description": "Read the full body of an email by message ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "message_id": {"type": "string"},
            },
            "required": ["message_id"],
        },
    },
    {
        "name": "gmail_send",
        "description": "Send an email from Haim's Gmail account.",
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "Recipient email"},
                "subject": {"type": "string"},
                "body": {"type": "string", "description": "Plain text body"},
            },
            "required": ["to", "subject", "body"],
        },
    },
    {
        "name": "gmail_draft",
        "description": "Create a draft email (does not send).",
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to", "subject", "body"],
        },
    },
]


def _extract_body(payload) -> str:
    """Extract plain text body from Gmail message payload."""
    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")
    for part in payload.get("parts", []):
        result = _extract_body(part)
        if result:
            return result
    return ""


async def dispatch_gmail(name: str, input: dict) -> str:
    try:
        svc = _get_service()

        if name == "gmail_search":
            result = svc.users().messages().list(
                userId="me",
                q=input["query"],
                maxResults=input.get("max_results", 10),
            ).execute()
            messages = result.get("messages", [])
            if not messages:
                return "No emails found."
            lines = []
            for m in messages:
                msg = svc.users().messages().get(userId="me", id=m["id"], format="metadata",
                    metadataHeaders=["From", "Subject", "Date"]).execute()
                headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
                lines.append(f"- [{m['id']}] {headers.get('Date', '')} | From: {headers.get('From', '')} | {headers.get('Subject', '(no subject)')}")
            return "\n".join(lines)

        elif name == "gmail_read":
            msg = svc.users().messages().get(userId="me", id=input["message_id"], format="full").execute()
            headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
            body = _extract_body(msg["payload"])
            return (
                f"From: {headers.get('From')}\n"
                f"Date: {headers.get('Date')}\n"
                f"Subject: {headers.get('Subject')}\n\n"
                f"{body[:3000]}"
            )

        elif name in ("gmail_send", "gmail_draft"):
            message = MIMEText(input["body"])
            message["to"] = input["to"]
            message["subject"] = input["subject"]
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

            if name == "gmail_send":
                svc.users().messages().send(userId="me", body={"raw": raw}).execute()
                return f"Email sent to {input['to']}."
            else:
                svc.users().drafts().create(userId="me", body={"message": {"raw": raw}}).execute()
                return f"Draft created for {input['to']}."

        return f"Unknown Gmail tool: {name}"
    except Exception as e:
        return f"Gmail error: {e}"
