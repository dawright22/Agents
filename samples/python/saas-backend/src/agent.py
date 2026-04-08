# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

import asyncio
import re
import sys
import traceback
from os import environ

from dotenv import load_dotenv

from microsoft_agents.hosting.aiohttp import CloudAdapter
from microsoft_agents.hosting.core import (
    Authorization,
    AgentApplication,
    TurnState,
    TurnContext,
    MemoryStorage,
)
from microsoft_agents.authentication.msal import MsalConnectionManager
from microsoft_agents.activity import load_configuration_from_env

from .saas_client import SaaSBackendClient

load_dotenv()
agents_sdk_config = load_configuration_from_env(environ)

STORAGE = MemoryStorage()
CONNECTION_MANAGER = MsalConnectionManager(**agents_sdk_config)
ADAPTER = CloudAdapter(connection_manager=CONNECTION_MANAGER)
AUTHORIZATION = Authorization(STORAGE, CONNECTION_MANAGER, **agents_sdk_config)

AGENT_APP = AgentApplication[TurnState](
    storage=STORAGE, adapter=ADAPTER, authorization=AUTHORIZATION, **agents_sdk_config
)

# SaaS backend client for polling tasks
SAAS_CLIENT = SaaSBackendClient()

# In-memory store of the latest tasks fetched from the SaaS backend,
# keyed by conversation id so the polling loop can hand them off.
_pending_responses: dict[str, list[dict]] = {}


async def _poll_saas_backend():
    """Background loop that periodically checks the SaaS backend for tasks."""
    while True:
        try:
            await SAAS_CLIENT.send_heartbeat()
            tasks = await SAAS_CLIENT.check_for_tasks()
            for task in tasks:
                task_id = task.get("task_id", "unknown")
                payload = task.get("payload", {})

                # Process the task — here we simply echo the result back.
                result = {
                    "status": "processed",
                    "echo": payload,
                }
                await SAAS_CLIENT.complete_task(task_id, result)
        except Exception:
            traceback.print_exc()

        await asyncio.sleep(SAAS_CLIENT.poll_interval)


@AGENT_APP.conversation_update("membersAdded")
async def on_members_added(context: TurnContext, _state: TurnState):
    await context.send_activity(
        "Welcome! I'm the SaaS Backend Agent. "
        "I periodically check a SaaS backend for pending tasks and can relay status to you.\n\n"
        "Try saying **status** to see the backend health, or **check tasks** to trigger a manual poll."
    )
    return True


@AGENT_APP.message(re.compile(r"^status$", re.IGNORECASE))
async def on_status(context: TurnContext, _state: TurnState):
    alive = await SAAS_CLIENT.send_heartbeat()
    if alive:
        await context.send_activity("SaaS backend is **online** and responding to heartbeats.")
    else:
        await context.send_activity(
            "SaaS backend is **unreachable**. Check your `SAAS_BACKEND_URL` configuration."
        )


@AGENT_APP.message(re.compile(r"^check tasks$", re.IGNORECASE))
async def on_check_tasks(context: TurnContext, _state: TurnState):
    tasks = await SAAS_CLIENT.check_for_tasks()
    if tasks:
        lines = [f"- **{t.get('task_id', 'n/a')}**: {t.get('payload', {})}" for t in tasks]
        await context.send_activity(f"Found {len(tasks)} pending task(s):\n" + "\n".join(lines))
        for task in tasks:
            result = {"status": "processed", "echo": task.get("payload", {})}
            await SAAS_CLIENT.complete_task(task.get("task_id", ""), result)
        await context.send_activity("All tasks have been processed and reported back.")
    else:
        await context.send_activity("No pending tasks from the SaaS backend.")


@AGENT_APP.activity("message")
async def on_message(context: TurnContext, _state: TurnState):
    await context.send_activity(
        f"You said: {context.activity.text}\n\n"
        "I'm primarily a backend-polling agent. "
        "Try **status** or **check tasks** to interact with the SaaS backend."
    )


@AGENT_APP.error
async def on_error(context: TurnContext, error: Exception):
    print(f"\n [on_turn_error] unhandled error: {error}", file=sys.stderr)
    traceback.print_exc()
    await context.send_activity("The agent encountered an error or bug.")
