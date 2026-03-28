"""Google Calendar tool implementations."""

import base64
import json
import os
from datetime import datetime, timezone
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
]

# Cache credentials in memory so we don't re-parse + re-refresh on every call
_cached_creds: Credentials | None = None


def _get_credentials() -> Credentials:
    global _cached_creds

    if _cached_creds and _cached_creds.valid:
        return _cached_creds

    b64 = os.getenv("GOOGLE_TOKEN_B64")
    if b64:
        token_data = json.loads(base64.b64decode(b64).decode())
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
    return build("calendar", "v3", credentials=_get_credentials(), cache_discovery=False)


CALENDAR_TOOLS = [
    {
        "name": "gcal_list_events",
        "description": "List calendar events. Can look forward (upcoming) or backward (past meetings).",
        "input_schema": {
            "type": "object",
            "properties": {
                "days_ahead": {"type": "integer", "description": "How many days ahead to look (default 7). Use 0 to get today only."},
                "days_back": {"type": "integer", "description": "How many days back to include (default 0). Set to 1 to include yesterday, 7 for last week."},
                "calendar_id": {"type": "string", "description": "Calendar ID (default: primary)"},
            },
        },
    },
    {
        "name": "gcal_create_event",
        "description": "Create a new calendar event with optional Google Meet.",
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {"type": "string", "description": "Event title"},
                "start": {"type": "string", "description": "Start datetime ISO 8601, e.g. 2026-03-26T10:00:00"},
                "end": {"type": "string", "description": "End datetime ISO 8601"},
                "description": {"type": "string"},
                "attendees": {"type": "array", "items": {"type": "string"}, "description": "List of email addresses"},
                "add_meet": {"type": "boolean", "description": "Add Google Meet link (default false)"},
                "timezone": {"type": "string", "description": "Timezone (default: Asia/Jerusalem)"},
            },
            "required": ["summary", "start", "end"],
        },
    },
    {
        "name": "gcal_delete_event",
        "description": "Delete a calendar event by event ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "event_id": {"type": "string"},
                "calendar_id": {"type": "string"},
            },
            "required": ["event_id"],
        },
    },
    {
        "name": "gcal_get_freebusy",
        "description": "Check free/busy time for a time range.",
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Date to check, e.g. 2026-03-26"},
            },
            "required": ["date"],
        },
    },
]


async def dispatch_calendar(name: str, input: dict) -> str:
    try:
        svc = _get_service()

        if name == "gcal_list_events":
            from datetime import timedelta, timezone as tz
            import zoneinfo
            days = input.get("days_ahead", 7)
            days_back = input.get("days_back", 0)
            cal_id = input.get("calendar_id", "primary")
            israel = zoneinfo.ZoneInfo("Asia/Jerusalem")
            now = datetime.now(israel)
            time_min = (now - timedelta(days=days_back)).isoformat()
            time_max = (now + timedelta(days=days)).isoformat()
            result = svc.events().list(
                calendarId=cal_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
                maxResults=20,
            ).execute()
            events = result.get("items", [])
            if not events:
                return "No upcoming events."
            lines = []
            for e in events:
                start = e["start"].get("dateTime", e["start"].get("date"))
                lines.append(f"- {start}: {e.get('summary', '(no title)')} [ID: {e['id']}]")
            return "\n".join(lines)

        elif name == "gcal_create_event":
            tz = input.get("timezone", "Asia/Jerusalem")
            event = {
                "summary": input["summary"],
                "start": {"dateTime": input["start"], "timeZone": tz},
                "end": {"dateTime": input["end"], "timeZone": tz},
            }
            if input.get("description"):
                event["description"] = input["description"]
            if input.get("attendees"):
                event["attendees"] = [{"email": e} for e in input["attendees"]]
            if input.get("add_meet"):
                import uuid
                event["conferenceData"] = {
                    "createRequest": {
                        "requestId": str(uuid.uuid4()),
                        "conferenceSolutionKey": {"type": "hangoutsMeet"},
                    }
                }
            created = svc.events().insert(
                calendarId="primary",
                body=event,
                conferenceDataVersion=1 if input.get("add_meet") else 0,
                sendUpdates="all" if input.get("attendees") else "none",
            ).execute()
            meet = created.get("hangoutLink", "")
            return f"Event created: {created.get('summary')} | {created['start'].get('dateTime')} | ID: {created['id']}" + (f" | Meet: {meet}" if meet else "")

        elif name == "gcal_delete_event":
            svc.events().delete(
                calendarId=input.get("calendar_id", "primary"),
                eventId=input["event_id"],
            ).execute()
            return "Event deleted."

        elif name == "gcal_get_freebusy":
            from datetime import timedelta
            date = input["date"]
            time_min = f"{date}T00:00:00+02:00"
            time_max = f"{date}T23:59:59+02:00"
            result = svc.freebusy().query(body={
                "timeMin": time_min,
                "timeMax": time_max,
                "items": [{"id": "primary"}],
            }).execute()
            busy = result["calendars"]["primary"]["busy"]
            if not busy:
                return f"{date}: Fully free."
            blocks = [f"  Busy: {b['start']} → {b['end']}" for b in busy]
            return f"{date} busy blocks:\n" + "\n".join(blocks)

        return f"Unknown calendar tool: {name}"
    except Exception as e:
        import traceback, logging
        logging.getLogger(__name__).error(f"Calendar error:\n{traceback.format_exc()}")
        return f"Calendar error: {e}"
