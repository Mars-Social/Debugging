import asyncio
import inspect
import logging
from typing import Any, Coroutine, List, Optional

logger = logging.getLogger("DebuggingEngine")


class Engine:
    def __init__(self, event_bus: Optional[Any] = None):
        self.event_bus = event_bus
        self.running = False
        self._tasks: List[asyncio.Task] = []

    def _on_task_done(self, task: asyncio.Task) -> None:
        try:
            self._tasks.remove(task)
        except ValueError:
            pass

        if task.cancelled():
            logger.info("Një detyrë në sfond u anulua.")
            return

        exc = task.exception()
        if exc is not None:
            logger.error(f"Një detyrë në sfond dështoi me gabim: {exc}")

    async def _emit_event(self, event_name: str, payload: dict) -> None:
        if not self.event_bus or not hasattr(self.event_bus, "publish"):
            return

        result = self.event_bus.publish(event_name, payload)
        if inspect.isawaitable(result):
            await result

    async def start(self) -> None:
        if self.running:
            return
        self.running = True
        logger.info("Motorri kryesor (Engine) u nis me sukses.")
        await self._emit_event("SYSTEM_START", {"status": "running"})

    async def stop(self) -> None:
        if not self.running and not self._tasks:
            return
        self.running = False
        logger.info("Motorri kryesor po mbyllet...")

        tasks_to_cancel = list(self._tasks)
        for task in tasks_to_cancel:
            if not task.done():
                task.cancel()

        if tasks_to_cancel:
            await asyncio.gather(*tasks_to_cancel, return_exceptions=True)

        self._tasks.clear()
        await self._emit_event("SYSTEM_STOP", {"status": "stopped"})
        logger.info("Motorri u mbyll plotësisht.")

    def add_background_task(self, coro: Coroutine[Any, Any, Any]) -> Optional[asyncio.Task]:
        try:
            task = asyncio.create_task(coro)
        except RuntimeError as e:
            logger.error(f"Nuk mund të krijohet detyra në sfond (nuk ka event loop aktiv): {e}")
            coro.close()
            return None

        self._tasks.append(task)
        task.add_done_callback(self._on_task_done)
        return task
