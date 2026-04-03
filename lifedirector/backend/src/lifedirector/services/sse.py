"""
Server-Sent Events manager.

Each connected client gets its own asyncio.Queue.
The router streams from that queue; services push events into it.

For single-user / single-server use (SQLite app). Replace with Redis
pub/sub if you ever go multi-process.
"""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from typing import AsyncGenerator

import structlog

log = structlog.get_logger()


class SSEManager:
    def __init__(self) -> None:
        # user_id → list of active queues (one per open browser tab)
        self._queues: dict[int, list[asyncio.Queue]] = defaultdict(list)

    def subscribe(self, user_id: int) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._queues[user_id].append(q)
        log.debug("sse_subscribe", user_id=user_id, active=len(self._queues[user_id]))
        return q

    def unsubscribe(self, user_id: int, q: asyncio.Queue) -> None:
        try:
            self._queues[user_id].remove(q)
        except ValueError:
            pass
        log.debug("sse_unsubscribe", user_id=user_id, active=len(self._queues[user_id]))

    async def emit(self, user_id: int, event: str, data: dict) -> None:
        payload = json.dumps({"event": event, "data": data})
        queues = list(self._queues.get(user_id, []))
        for q in queues:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                log.warning("sse_queue_full", user_id=user_id, event=event)

    async def stream(self, user_id: int) -> AsyncGenerator[str, None]:
        """Yield SSE-formatted strings until the client disconnects."""
        q = self.subscribe(user_id)
        try:
            # Send a keep-alive comment immediately on connect
            yield ": connected\n\n"
            while True:
                try:
                    payload = await asyncio.wait_for(q.get(), timeout=25.0)
                    yield f"data: {payload}\n\n"
                except asyncio.TimeoutError:
                    # Keep-alive ping every 25s to prevent proxy timeouts
                    yield ": ping\n\n"
        finally:
            self.unsubscribe(user_id, q)


# Module-level singleton — import this everywhere
sse_manager = SSEManager()
