"""MCP observe frame dimensions, server instructions and act command grammar.

An external MCP caller needs the JPEG pixel dimensions from `freefall_observe`
and the command syntax from `freefall_act` without inspecting the image file
out of band or guessing commands.

Offline: in-memory MCP session with synthetic frames, no real capture or input.
"""

from __future__ import annotations

import asyncio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from freefall.mcp import MCP_INSTRUCTIONS, build
from test_server import client


def test_observe_returns_frame_dimensions_with_jpeg():
    async def run():
        async with client() as (_ws, s), create_connected_server_and_client_session(build(s)) as c:
            obs = await c.call_tool("freefall_observe", {})
            assert not obs.isError
            meta = json.loads(obs.content[0].text)
            assert meta["width"] == 128 and meta["height"] == 96
            assert meta["seq"] >= 1
            assert obs.content[1].mimeType == "image/jpeg"

    asyncio.run(run())


def test_mcp_server_advertises_instructions_and_act_grammar():
    async def run():
        async with client() as (_ws, s), create_connected_server_and_client_session(build(s)) as c:
            init = await c.initialize()
            assert init.instructions == MCP_INSTRUCTIONS
            tools = {tool.name: tool for tool in (await c.list_tools()).tools}
            act_desc = tools["freefall_act"].description or ""
            for verb in ("click X Y", 'type "text"', "press KEY", "scroll X Y", "wait MS"):
                assert verb in act_desc, act_desc
            obs_desc = tools["freefall_observe"].description or ""
            assert "width" in obs_desc and "height" in obs_desc

    asyncio.run(run())
