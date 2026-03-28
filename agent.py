"""
Apex agent loop — Claude tool-use with typing keepalive.
"""

import asyncio
import logging
import os
import traceback
from anthropic import AsyncAnthropic
from telegram import Bot
from telegram.constants import ChatAction

import db
import memory
from tools import ALL_TOOLS, dispatch_tool

logger = logging.getLogger(__name__)
MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 4096


def _anthropic():
    return AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


async def _typing_keepalive(bot: Bot, chat_id: int, stop_event: asyncio.Event):
    while not stop_event.is_set():
        try:
            await bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
        except Exception:
            pass
        await asyncio.sleep(4)


async def run_agent(
    bot: Bot,
    chat_id: int,
    user_id: int,
    user_text: str,
    display_text: str | None = None,
):
    """
    Run the Claude tool-use loop.
    user_text: the prompt sent to Claude (may be an expanded skill prompt).
    display_text: what gets saved to conversation history (the original user message).
    """
    stop_typing = asyncio.Event()
    typing_task = asyncio.create_task(_typing_keepalive(bot, chat_id, stop_typing))

    try:
        history = await db.load_history(user_id)
        system_prompt = memory.build_system_prompt()

        # Save what the user actually typed (not the expanded skill prompt)
        history_text = display_text or user_text
        await db.save_turn(user_id, "user", history_text)

        messages = history + [{"role": "user", "content": user_text}]

        iteration = 0
        max_iterations = 15

        while iteration < max_iterations:
            iteration += 1

            response = await _anthropic().messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=system_prompt,
                tools=ALL_TOOLS,
                messages=messages,
            )

            if response.stop_reason == "end_turn":
                text_parts = [block.text for block in response.content if block.type == "text"]
                reply = "\n".join(text_parts).strip()
                if reply:
                    stop_typing.set()
                    # Split long messages (Telegram 4096 char limit)
                    for chunk in _split_message(reply):
                        await bot.send_message(
                            chat_id=chat_id,
                            text=chunk,
                            parse_mode="Markdown",
                        )
                    await db.save_turn(user_id, "assistant", reply)
                break

            elif response.stop_reason == "tool_use":
                tool_results = []
                assistant_content = [block.model_dump() for block in response.content]

                for block in response.content:
                    if block.type == "tool_use":
                        result = await dispatch_tool(block.name, block.input)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": str(result),
                        })

                messages.append({"role": "assistant", "content": assistant_content})
                messages.append({"role": "user", "content": tool_results})

            else:
                await bot.send_message(chat_id=chat_id, text="_(unexpected state)_", parse_mode="Markdown")
                break

    except Exception as e:
        logger.error(f"Agent error:\n{traceback.format_exc()}")
        stop_typing.set()
        await bot.send_message(chat_id=chat_id, text=f"Error: {e}")
    finally:
        stop_typing.set()
        typing_task.cancel()
        try:
            await typing_task
        except asyncio.CancelledError:
            pass


def _split_message(text: str, limit: int = 4000) -> list[str]:
    """Split long messages to stay within Telegram's 4096 char limit."""
    if len(text) <= limit:
        return [text]
    chunks = []
    while text:
        if len(text) <= limit:
            chunks.append(text)
            break
        split_at = text.rfind("\n", 0, limit)
        if split_at == -1:
            split_at = limit
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return chunks
