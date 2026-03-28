"""URL content extraction tool — reads any public URL (LinkedIn, Instagram, Facebook posts, articles)
and optionally saves extracted knowledge to Notion."""

import os
from tavily import AsyncTavilyClient

WALLED_DOMAINS = ("instagram.com", "facebook.com", "fb.com", "linkedin.com/feed", "linkedin.com/posts")

WEB_EXTRACT_TOOLS = [
    {
        "name": "url_extract",
        "description": (
            "Extract content and knowledge from any public URL — articles, blog posts, public pages. "
            "Note: Instagram, Facebook, and LinkedIn posts are behind login walls and cannot be fetched automatically — "
            "ask Haim to paste the text instead. Can summarize and optionally save to Notion."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "The URL to extract content from"},
                "save_to_notion": {
                    "type": "boolean",
                    "description": "If true, save the extracted content as a Notion page"
                },
                "notion_title": {
                    "type": "string",
                    "description": "Title for the Notion page if saving (required if save_to_notion is true)"
                },
                "notion_parent_id": {
                    "type": "string",
                    "description": "Parent Notion page ID to save under. Defaults to Haim 2026 root."
                },
            },
            "required": ["url"],
        },
    }
]


async def dispatch_web_extract(name: str, input: dict) -> str:
    if name != "url_extract":
        return f"Unknown tool: {name}"

    try:
        url = input["url"]
        if any(domain in url for domain in WALLED_DOMAINS):
            return (
                "This link is behind a login wall (Instagram/Facebook/LinkedIn) — "
                "I can't access the content directly.\n\n"
                "Please paste the post text and I'll extract the key points and save to Notion."
            )

        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            return "Error: TAVILY_API_KEY not set"

        client = AsyncTavilyClient(api_key=api_key)
        result = await client.extract(urls=[input["url"]])

        if not result or not result.get("results"):
            return f"Could not extract content from {input['url']}"

        extracted = result["results"][0]
        raw_content = extracted.get("raw_content", "")

        if not raw_content:
            return f"No content found at {input['url']}"

        # Truncate for summary (keep first 6000 chars for Claude to work with)
        content_preview = raw_content[:6000]

        summary = (
            f"*Source:* {input['url']}\n\n"
            f"{content_preview}"
        )

        # Save to Notion if requested
        if input.get("save_to_notion"):
            from tools.notion import dispatch_notion
            title = input.get("notion_title") or "Extracted Content"
            parent_id = input.get("notion_parent_id", "320432d2-c110-8036-8969-f615bea5e4ef")

            await dispatch_notion("notion_page_create", {
                "title": title,
                "parent_page_id": parent_id,
                "content": f"Source: {input['url']}\n\n{content_preview[:4000]}",
                "icon": "🔗",
            })
            summary += f"\n\n✅ Saved to Notion as *{title}*"

        return summary

    except Exception as e:
        return f"Extraction error: {e}"
