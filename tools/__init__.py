from tools.google_calendar import CALENDAR_TOOLS, dispatch_calendar
from tools.gmail import GMAIL_TOOLS, dispatch_gmail
from tools.notion import NOTION_TOOLS, dispatch_notion
from tools.whatsapp import WHATSAPP_TOOLS, dispatch_whatsapp
from tools.web_search import WEB_SEARCH_TOOLS, dispatch_web_search
from tools.memory_write import MEMORY_WRITE_TOOLS, dispatch_memory_write
from tools.web_extract import WEB_EXTRACT_TOOLS, dispatch_web_extract

ALL_TOOLS = (
    CALENDAR_TOOLS
    + GMAIL_TOOLS
    + NOTION_TOOLS
    + WHATSAPP_TOOLS
    + WEB_SEARCH_TOOLS
    + MEMORY_WRITE_TOOLS
    + WEB_EXTRACT_TOOLS
)


async def dispatch_tool(name: str, input: dict) -> str:
    if name.startswith("gcal_"):
        return await dispatch_calendar(name, input)
    elif name.startswith("gmail_"):
        return await dispatch_gmail(name, input)
    elif name.startswith("notion_"):
        return await dispatch_notion(name, input)
    elif name.startswith("wa_"):
        return await dispatch_whatsapp(name, input)
    elif name == "web_search":
        return await dispatch_web_search(name, input)
    elif name == "memory_write":
        return await dispatch_memory_write(name, input)
    elif name == "url_extract":
        return await dispatch_web_extract(name, input)
    return f"Unknown tool: {name}"
