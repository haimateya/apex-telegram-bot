"""Notion tool implementations."""

import json
import os
from notion_client import AsyncClient

CRM_DB_ID = os.getenv("NOTION_CRM_DB_ID", "")
SAVED_LINKS_DB_ID = os.getenv("NOTION_SAVED_LINKS_DB_ID", "")
ROOT_PAGE_ID = os.getenv("NOTION_ROOT_PAGE_ID", "")


def _client():
    token = os.getenv("NOTION_TOKEN")
    if not token:
        raise ValueError("NOTION_TOKEN environment variable is not set")
    return AsyncClient(auth=token)


NOTION_TOOLS = [
    {
        "name": "notion_search",
        "description": "Search Notion workspace for pages or databases.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "notion_crm_query",
        "description": "Query the CRM database. Filter by name or company.",
        "input_schema": {
            "type": "object",
            "properties": {
                "filter_name": {"type": "string", "description": "Filter contacts whose name contains this string"},
                "filter_company": {"type": "string", "description": "Filter by company name"},
                "max_results": {"type": "integer", "description": "Max results (default 20)"},
            },
        },
    },
    {
        "name": "notion_crm_add",
        "description": "Add a new contact to the CRM.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "role": {"type": "string"},
                "company": {"type": "string"},
                "phone": {"type": "string"},
                "stage": {"type": "string", "enum": ["Intro", "Discovery", "Relationship"]},
                "strength": {"type": "string", "enum": ["New", "Warm", "Strong"]},
                "priority": {"type": "string", "enum": ["🔴 High", "🟡 Medium", "🟢 Low"]},
                "type": {"type": "string", "enum": ["VC", "Founder", "Investor", "Startup", "Ecosystem"]},
                "source": {"type": "string"},
                "next_action": {"type": "string"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "notion_crm_update",
        "description": "Update an existing CRM contact by page ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "page_id": {"type": "string"},
                "role": {"type": "string"},
                "company": {"type": "string"},
                "phone": {"type": "string"},
                "stage": {"type": "string"},
                "strength": {"type": "string"},
                "priority": {"type": "string"},
                "next_action": {"type": "string"},
                "last_contact": {"type": "string", "description": "Date string YYYY-MM-DD"},
                "relation_property": {"type": "string", "description": "Name of the relation property to update"},
                "related_page_ids": {"type": "array", "items": {"type": "string"}, "description": "List of Notion page IDs to link via the relation property"},
            },
            "required": ["page_id"],
        },
    },
    {
        "name": "notion_save_link",
        "description": "Save a URL to the Saved Links database in Notion.",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "title": {"type": "string", "description": "Short title. If unknown, derive from the URL domain."},
                "source": {"type": "string", "enum": ["Article", "LinkedIn", "Instagram", "Facebook", "YouTube", "Twitter/X", "Podcast", "Tool", "Other"]},
                "tags": {"type": "array", "items": {"type": "string"}, "description": "Relevant topic tags"},
                "notes": {"type": "string", "description": "Optional note about why this was saved"},
            },
            "required": ["url", "title", "source"],
        },
    },
    {
        "name": "notion_page_fetch",
        "description": "Fetch the content of a Notion page or database by ID or URL.",
        "input_schema": {
            "type": "object",
            "properties": {
                "page_id": {"type": "string"},
            },
            "required": ["page_id"],
        },
    },
    {
        "name": "notion_page_create",
        "description": "Create a new Notion page (or sub-page) under a parent page. Supports markdown-style content: # H1, ## H2, ### H3, - bullet, plain paragraphs.",
        "input_schema": {
            "type": "object",
            "properties": {
                "parent_page_id": {"type": "string", "description": "ID or URL of the parent page. Defaults to NOTION_ROOT_PAGE_ID if omitted."},
                "title": {"type": "string", "description": "Page title"},
                "content": {"type": "string", "description": "Page body in simple markdown. Supports # headings, - bullets, plain paragraphs."},
                "icon": {"type": "string", "description": "Single emoji icon for the page, e.g. '📋'"},
            },
            "required": ["title"],
        },
    },
    {
        "name": "notion_page_append",
        "description": "Append content to an existing Notion page.",
        "input_schema": {
            "type": "object",
            "properties": {
                "page_id": {"type": "string"},
                "content": {"type": "string", "description": "Content to append in simple markdown."},
            },
            "required": ["page_id", "content"],
        },
    },
]


def _md_to_blocks(text: str) -> list:
    """Convert simple markdown text to Notion block objects."""
    blocks = []
    for line in text.splitlines():
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("### "):
            blocks.append({"object": "block", "type": "heading_3",
                           "heading_3": {"rich_text": [{"type": "text", "text": {"content": line[4:]}}]}})
        elif line.startswith("## "):
            blocks.append({"object": "block", "type": "heading_2",
                           "heading_2": {"rich_text": [{"type": "text", "text": {"content": line[3:]}}]}})
        elif line.startswith("# "):
            blocks.append({"object": "block", "type": "heading_1",
                           "heading_1": {"rich_text": [{"type": "text", "text": {"content": line[2:]}}]}})
        elif line.startswith("- ") or line.startswith("* "):
            blocks.append({"object": "block", "type": "bulleted_list_item",
                           "bulleted_list_item": {"rich_text": [{"type": "text", "text": {"content": line[2:]}}]}})
        else:
            blocks.append({"object": "block", "type": "paragraph",
                           "paragraph": {"rich_text": [{"type": "text", "text": {"content": line}}]}})
    return blocks


def _extract_page_id(id_or_url: str) -> str:
    """Extract UUID from Notion URL or return as-is."""
    if "notion.so" in id_or_url:
        part = id_or_url.split("/")[-1]
        if "-" in part:
            raw = part.split("-")[-1]
        else:
            raw = part
        if len(raw) == 32:
            return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"
    return id_or_url


async def dispatch_notion(name: str, input: dict) -> str:
    try:
        client = _client()

        if name == "notion_search":
            result = await client.search(query=input["query"], page_size=10)
            items = result.get("results", [])
            if not items:
                return "No results found."
            lines = []
            for item in items:
                title = ""
                if item["object"] == "page":
                    props = item.get("properties", {})
                    for key in ["Name", "title", "Title"]:
                        if key in props:
                            t = props[key].get("title", [])
                            if t:
                                title = t[0].get("plain_text", "")
                                break
                elif item["object"] == "database":
                    title_list = item.get("title", [])
                    if title_list:
                        title = title_list[0].get("plain_text", "")
                lines.append(f"- [{item['object']}] {title or '(untitled)'} | {item['url']} | ID: {item['id']}")
            return "\n".join(lines)

        elif name == "notion_crm_query":
            filters = []
            if input.get("filter_name"):
                filters.append({
                    "property": "Name",
                    "title": {"contains": input["filter_name"]}
                })
            if input.get("filter_company"):
                filters.append({
                    "property": "Company",
                    "rich_text": {"contains": input["filter_company"]}
                })

            query_params = {
                "database_id": CRM_DB_ID,
                "page_size": input.get("max_results", 20),
            }
            if len(filters) == 1:
                query_params["filter"] = filters[0]
            elif len(filters) > 1:
                query_params["filter"] = {"and": filters}

            result = await client.databases.query(**query_params)
            pages = result.get("results", [])
            if not pages:
                return "No contacts found."
            lines = []
            for p in pages:
                props = p["properties"]
                name_val = props["Name"]["title"][0]["plain_text"] if props["Name"]["title"] else "(no name)"
                role = props["Role"]["rich_text"][0]["plain_text"] if props["Role"]["rich_text"] else ""
                company = props["Company"]["rich_text"][0]["plain_text"] if props["Company"]["rich_text"] else ""
                stage = props["Stage"]["select"]["name"] if props["Stage"]["select"] else ""
                lines.append(f"- {name_val} | {role} @ {company} | {stage} | ID: {p['id']}")
            return "\n".join(lines)

        elif name == "notion_crm_add":
            from datetime import date
            props = {
                "Name": {"title": [{"text": {"content": input["name"]}}]},
                "Date Added": {"date": {"start": date.today().isoformat()}},
            }
            if input.get("role"):
                props["Role"] = {"rich_text": [{"text": {"content": input["role"]}}]}
            if input.get("company"):
                props["Company"] = {"rich_text": [{"text": {"content": input["company"]}}]}
            if input.get("phone"):
                props["Phone"] = {"phone_number": input["phone"]}
            if input.get("stage"):
                props["Stage"] = {"select": {"name": input["stage"]}}
            if input.get("strength"):
                props["Strength"] = {"select": {"name": input["strength"]}}
            if input.get("priority"):
                props["Priority"] = {"select": {"name": input["priority"]}}
            if input.get("type"):
                props["Type"] = {"select": {"name": input["type"]}}
            if input.get("source"):
                props["Source"] = {"select": {"name": input["source"]}}
            if input.get("next_action"):
                props["Next Action"] = {"rich_text": [{"text": {"content": input["next_action"]}}]}

            page = await client.pages.create(
                parent={"database_id": CRM_DB_ID},
                properties=props,
            )
            return f"Contact added: {input['name']} | ID: {page['id']}"

        elif name == "notion_crm_update":
            props = {}
            if input.get("role"):
                props["Role"] = {"rich_text": [{"text": {"content": input["role"]}}]}
            if input.get("company"):
                props["Company"] = {"rich_text": [{"text": {"content": input["company"]}}]}
            if input.get("phone"):
                props["Phone"] = {"phone_number": input["phone"]}
            if input.get("stage"):
                props["Stage"] = {"select": {"name": input["stage"]}}
            if input.get("strength"):
                props["Strength"] = {"select": {"name": input["strength"]}}
            if input.get("priority"):
                props["Priority"] = {"select": {"name": input["priority"]}}
            if input.get("next_action"):
                props["Next Action"] = {"rich_text": [{"text": {"content": input["next_action"]}}]}
            if input.get("last_contact"):
                props["Last Contact"] = {"date": {"start": input["last_contact"]}}
            if input.get("relation_property") and input.get("related_page_ids"):
                props[input["relation_property"]] = {
                    "relation": [{"id": pid} for pid in input["related_page_ids"]]
                }

            await client.pages.update(page_id=input["page_id"], properties=props)
            return f"Contact updated: {input['page_id']}"

        elif name == "notion_save_link":
            from datetime import date
            props = {
                "Name": {"title": [{"text": {"content": input["title"]}}]},
                "URL": {"url": input["url"]},
                "Source": {"select": {"name": input["source"]}},
                "Date Added": {"date": {"start": date.today().isoformat()}},
            }
            if input.get("tags"):
                props["Tags"] = {"multi_select": [{"name": t} for t in input["tags"]]}
            if input.get("notes"):
                props["Notes"] = {"rich_text": [{"text": {"content": input["notes"]}}]}
            await client.pages.create(
                parent={"database_id": SAVED_LINKS_DB_ID},
                properties=props,
            )
            return f"Saved: *{input['title']}*"

        elif name == "notion_page_fetch":
            page_id = _extract_page_id(input["page_id"])
            try:
                page = await client.pages.retrieve(page_id=page_id)
            except Exception:
                page = None
            if page is None or page.get("object") == "database":
                db = await client.databases.retrieve(page_id)
                title = "".join(t.get("plain_text", "") for t in db.get("title", []))
                result = await client.databases.query(database_id=page_id, page_size=20)
                rows = []
                for r in result.get("results", []):
                    props = r["properties"]
                    name_val = ""
                    for k, v in props.items():
                        if v["type"] == "title":
                            name_val = "".join(t.get("plain_text", "") for t in v["title"])
                            break
                    rows.append(f"• {name_val}" if name_val else "• (unnamed)")
                return f"*{title}* (database, {len(rows)} rows)\n" + "\n".join(rows[:20])
            blocks = await client.blocks.children.list(block_id=page_id)
            lines = []
            for block in blocks.get("results", []):
                btype = block["type"]
                content = block.get(btype, {})
                rich = content.get("rich_text", [])
                text = "".join(r.get("plain_text", "") for r in rich)
                if not text:
                    continue
                if btype == "heading_1":
                    lines.append(f"*{text}*")
                elif btype == "heading_2":
                    lines.append(f"*{text}*")
                elif btype == "heading_3":
                    lines.append(f"_{text}_")
                elif btype == "bulleted_list_item":
                    lines.append(f"• {text}")
                elif btype == "numbered_list_item":
                    lines.append(f"→ {text}")
                elif btype == "quote":
                    lines.append(f"❝ {text}")
                elif btype == "divider":
                    lines.append("—")
                else:
                    lines.append(text)
            return "\n".join(lines[:80]) or "(empty page)"

        elif name == "notion_page_create":
            parent_id = _extract_page_id(input.get("parent_page_id") or ROOT_PAGE_ID)
            props = {
                "title": {"title": [{"text": {"content": input["title"]}}]}
            }
            kwargs = {
                "parent": {"page_id": parent_id},
                "properties": props,
            }
            if input.get("icon"):
                kwargs["icon"] = {"type": "emoji", "emoji": input["icon"]}
            if input.get("content"):
                kwargs["children"] = _md_to_blocks(input["content"])
            page = await client.pages.create(**kwargs)
            return f"Page created: {input['title']} | ID: {page['id']} | URL: {page.get('url', '')}"

        elif name == "notion_page_append":
            page_id = _extract_page_id(input["page_id"])
            blocks = _md_to_blocks(input["content"])
            await client.blocks.children.append(block_id=page_id, children=blocks)
            return f"Content appended to page {page_id}."

        return f"Unknown Notion tool: {name}"
    except Exception as e:
        return f"Notion error: {e}"
