import asyncio
import json
from core.base_plugin import BasePlugin


class EventsStreamPlugin(BasePlugin):
    """
    Exposes a Server-Sent Events endpoint that forwards 'dashboard.file_changed'
    events to connected clients. Sends periodic pings to keep the connection alive.
    """

    def __init__(self, http, event_bus, logger):
        self.http = http
        self.event_bus = event_bus
        self.logger = logger

    async def on_boot(self):
        self.http.add_sse_endpoint("/api/events", self._sse_generator, tags=["Dashboard"])
        self.logger.info("[EventsStream] SSE endpoint registered at /api/events")

    async def _sse_generator(self, data=None):
        queue = asyncio.Queue()

        async def on_change(event):
            await queue.put(event.payload)

        await self.event_bus.subscribe("dashboard.file_changed", on_change)
        try:
            while True:
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=30)
                    yield f"event: update\ndata: {json.dumps(payload)}\n\n"
                except asyncio.TimeoutError:
                    yield "event: ping\ndata: {}\n\n"
        finally:
            await self.event_bus.unsubscribe("dashboard.file_changed", on_change)
