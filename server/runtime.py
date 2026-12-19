import asyncio
import logging
from asyncio import to_thread
from dataclasses import dataclass, field

from fastapi import HTTPException

from .contracts import Snapshot
from .inference import StreamError
from .profiles import select_route, wire_fields

logger = logging.getLogger(__name__)


@dataclass
class Live:
    stage: int = 2
    draft: str = ""
    offset: int = 0
    task: asyncio.Task | None = None
    metrics: dict = field(default_factory=dict)

    def publish(self, text):
        self.draft = text
        self.offset += 1


class Runtime:
    def __init__(self, store, settings, generate):
        self.store = store
        self.routes = {settings.id: settings}
        self.generate = generate
        self.active = {}

    async def start(self):
        await to_thread(self.store.startup)

    async def stop(self):
        tasks = [live.task for live in self.active.values()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await to_thread(self.store.shutdown)

    async def submit(self, owner, cid, command):
        route = select_route(self.routes, command)
        tid, status, created = await to_thread(
            self.store.reserve, owner, cid, command, route.profile
        )
        if created:
            live = self.active[tid] = Live()
            live.task = asyncio.create_task(self.work(owner, cid, tid, live, route))
            live.task.add_done_callback(lambda _: self.active.pop(tid, None))
        return tid, status

    async def work(self, owner, cid, tid, live, route):
        metrics = live.metrics

        async def advance(data):
            if not await to_thread(self.store.advance, tid, data):
                raise asyncio.CancelledError
            live.stage += 1

        try:
            messages, context = await to_thread(self.store.context, owner, cid, tid)
            await advance(context)
            await advance({**route.profile, "stream": True, "request_options": wire_fields(route)})
            metrics.update(reasoning_seen=False, cost_usd=None)
            answer = await self.generate(route, messages, live.publish, metrics)
            await advance(metrics)
            if not answer.strip():
                raise StreamError("empty_answer")
            await advance({"nonempty": True, "public_only": True, "characters": len(answer)})
            await to_thread(self.store.commit, owner, cid, tid, answer)
        except asyncio.CancelledError:
            await to_thread(self.store.end, owner, tid, "interrupted", "service_restart", metrics)
        except StreamError as error:
            await to_thread(self.store.end, owner, tid, "failed", str(error), metrics)
        except HTTPException as error:
            reason = "session_revoked" if error.status_code == 401 else "internal_error"
            await to_thread(self.store.end, owner, tid, "interrupted", reason, metrics)
        except Exception as error:  # noqa: BLE001 - isolate failures at the supervised task boundary
            logger.error("Turn %s failed (%s)", tid, type(error).__name__)
            await to_thread(self.store.end, owner, tid, "failed", "internal_error", metrics)

    async def cancel(self, owner, tid):
        live = self.active.get(tid)
        metrics = live.metrics.copy() if live else None
        status = await to_thread(self.store.end, owner, tid, "cancelled", "user_cancelled", metrics)
        if live and status == "cancelled":
            live.task.cancel()
        return status

    async def events(self, owner, tid):
        # Each event replaces the previous snapshot. A lost draft never needs replay.
        last = None
        while live := self.active.get(tid):
            state = Snapshot(
                status="running", stage=live.stage, draft=live.draft, offset=live.offset
            )
            if state != last:
                if not await to_thread(self.store.authorized, owner):
                    return
                yield "event: snapshot\ndata: " + state.model_dump_json() + "\n\n"
                last = state
            await asyncio.sleep(0.06)
        try:
            trace = await to_thread(self.store.trace, owner, tid)
        except HTTPException as error:
            if error.status_code == 401:
                return
            raise
        final = Snapshot(status=trace["status"], stage=len(trace["stages"]), draft="", offset=0)
        yield "event: terminal\ndata: " + final.model_dump_json() + "\n\n"
