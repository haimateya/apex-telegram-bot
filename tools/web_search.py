"""Web search tool — powered by Tavily."""

import os
from tavily import AsyncTavilyClient

WEB_SEARCH_TOOLS = [
    {
        "name": "web_search",
        "description": (
            "Search the web for current information. Use for news, recent events, "
            "company research, people lookups, or anything not in memory."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "max_results": {"type": "integer", "description": "Default 5"},
                "search_depth": {
                    "type": "string",
                    "enum": ["basic", "advanced"],
                    "description": "basic = fast, advanced = more thorough (2 credits)",
                },
            },
            "required": ["query"],
        },
    }
]


async def dispatch_web_search(name: str, input: dict) -> str:
    try:
        api_key = os.getenv("TAVILY_API_KEY")
        if not api_key:
            return "Error: TAVILY_API_KEY not set."
        client = AsyncTavilyClient(api_key=api_key)
        response = await client.search(
            query=input["query"],
            max_results=input.get("max_results", 5),
            search_depth=input.get("search_depth", "basic"),
            include_answer=True,
        )
        lines = []
        if response.get("answer"):
            lines.append(f"Summary: {response['answer']}\n")
        for r in response.get("results", []):
            lines.append(f"- {r['title']}\n  {r['url']}\n  {r.get('content', '')[:300]}")
        return "\n".join(lines) if lines else "No results found."
    except Exception as e:
        return f"Web search error: {e}"
