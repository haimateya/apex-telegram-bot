"""Memory write tool — lets the bot persist new facts to memory files."""

import os

MEMORY_WRITE_TOOLS = [
    {
        "name": "memory_write",
        "description": (
            "Save or update a memory file. Use when Haim explicitly asks to remember "
            "something, or when you learn important context that should persist across sessions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "Target file e.g. 'user_haim.md', 'project_key_contacts.md'",
                },
                "content": {
                    "type": "string",
                    "description": "Full updated file content (entire file, not a diff)",
                },
            },
            "required": ["filename", "content"],
        },
    }
]


async def dispatch_memory_write(name: str, input: dict) -> str:
    try:
        filename = input["filename"]
        if not filename.endswith(".md") or "/" in filename or ".." in filename:
            return "Error: invalid filename"
        memory_dir = os.getenv("MEMORY_PATH", "/data/memory")
        os.makedirs(memory_dir, exist_ok=True)
        path = os.path.join(memory_dir, filename)
        with open(path, "w") as f:
            f.write(input["content"])
        return f"Memory updated: {filename}"
    except Exception as e:
        return f"Memory write error: {e}"
