"""Every MCP tool answers a bad argument with an error, and names what to fix.

A caller of `freefall_act` or `freefall_point` is another agent, not a person
reading a traceback: it gets one tool result and has to act on it. So a bad
argument comes back as `isError`, with a sentence that says which argument is
wrong, and never as a stack.
"""

from __future__ import annotations

import asyncio

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from freefall.mcp import build
from test_server import client

BAD_CALLS = [
    ("freefall_run_task", {"text": ""}),
    ("freefall_run_task", {"text": "x", "provider": "bogus:y"}),
    ("freefall_act", {"lines": []}),
    ("freefall_act", {"lines": ["bogus"]}),
    ("freefall_task_status", {"id": 999}),
    ("freefall_point", {"instruction": ""}),
    ("freefall_decide", {"questions": [{"name": "q"}]}),
    ("freefall_set_mode", {"mode": "drive"}),
]


def error_text(result) -> str:
    return " ".join(part.text for part in result.content if getattr(part, "text", None))


@pytest.mark.parametrize(("name", "args"), BAD_CALLS)
def test_a_bad_call_is_a_tool_error_with_a_sentence(name, args):
    async def run():
        async with client() as (ws, s), create_connected_server_and_client_session(build(s)) as c:
            result = await c.call_tool(name, args)
            assert result.isError, f"{name} accepted {args}"
            text = error_text(result)
            assert text.strip(), f"{name} said nothing"
            assert "Traceback" not in text and 'File "' not in text, text
            return text

    text = asyncio.run(run())
    assert text


def test_point_says_the_instruction_is_missing():
    """`point ""` used to reach the command parser and come back as
    "invalid command batch", which names neither the tool nor the argument."""

    async def run():
        async with client() as (ws, s), create_connected_server_and_client_session(build(s)) as c:
            return error_text(await c.call_tool("freefall_point", {"instruction": ""}))

    text = asyncio.run(run())
    assert "instruction" in text and "invalid command batch" not in text


def test_observe_includes_dimensions_and_act_observe_returns_screenshot():
    import json

    async def run():
        async with client() as (ws, s), create_connected_server_and_client_session(build(s)) as c:
            obs = await c.call_tool("freefall_observe", {})
            assert not obs.isError
            meta = json.loads(obs.content[0].text)
            assert meta["width"] > 0 and meta["height"] > 0
            assert obs.content[1].mimeType == "image/jpeg"

            acted = await c.call_tool("freefall_act", {"lines": ["click 10 20"], "observe": True})
            assert not acted.isError
            act_meta = json.loads(acted.content[0].text)
            assert act_meta["results"]
            assert act_meta["width"] == meta["width"] and act_meta["height"] == meta["height"]
            assert acted.content[1].mimeType == "image/jpeg"

    asyncio.run(run())


def test_displays_on_linux_reports_clear_error(monkeypatch):
    import sys

    from freefall.capture import displays

    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(RuntimeError, match="freefall serve"):
        displays.list_displays()
    with pytest.raises(RuntimeError, match="freefall serve"):
        displays.cursor_position()
