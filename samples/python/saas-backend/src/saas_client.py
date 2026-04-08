# Copyright (c) Microsoft Corporation. All rights reserved.
# Licensed under the MIT License.

import asyncio
import logging
from os import environ
from typing import Any

import aiohttp
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class SaaSBackendClient:
    """Client for polling a SaaS backend for pending tasks and submitting results."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        poll_interval: int | None = None,
    ):
        self._base_url = (base_url or environ.get("SAAS_BACKEND_URL", "")).rstrip("/")
        self._api_key = api_key or environ.get("SAAS_API_KEY", "")
        self._poll_interval = poll_interval or int(
            environ.get("SAAS_POLL_INTERVAL_SECONDS", "10")
        )
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=30)
            self._session = aiohttp.ClientSession(
                timeout=timeout,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._session

    async def check_for_tasks(self) -> list[dict[str, Any]]:
        """Poll the SaaS backend for pending tasks.

        Returns a list of task dicts. Each task is expected to have at
        least ``task_id`` and ``payload`` keys.
        """
        session = await self._get_session()
        url = f"{self._base_url}/api/tasks/pending"
        try:
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    tasks = data if isinstance(data, list) else data.get("tasks", [])
                    logger.info("Fetched %d pending task(s) from SaaS backend", len(tasks))
                    return tasks
                logger.warning(
                    "SaaS backend returned status %d when checking tasks", resp.status
                )
                return []
        except aiohttp.ClientError as exc:
            logger.error("Error polling SaaS backend: %s", exc)
            return []

    async def complete_task(self, task_id: str, result: dict[str, Any]) -> bool:
        """Report a completed task back to the SaaS backend."""
        session = await self._get_session()
        url = f"{self._base_url}/api/tasks/{task_id}/complete"
        try:
            async with session.post(url, json=result) as resp:
                if resp.status in (200, 201, 204):
                    logger.info("Task %s completed successfully", task_id)
                    return True
                logger.warning(
                    "SaaS backend returned status %d for task %s completion",
                    resp.status,
                    task_id,
                )
                return False
        except aiohttp.ClientError as exc:
            logger.error("Error completing task %s: %s", task_id, exc)
            return False

    async def send_heartbeat(self) -> bool:
        """Send a heartbeat to the SaaS backend so it knows the agent is alive."""
        session = await self._get_session()
        url = f"{self._base_url}/api/agent/heartbeat"
        try:
            async with session.post(url, json={}) as resp:
                return resp.status in (200, 201, 204)
        except aiohttp.ClientError as exc:
            logger.error("Heartbeat failed: %s", exc)
            return False

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    @property
    def poll_interval(self) -> int:
        return self._poll_interval
