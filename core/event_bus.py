import asyncio
import inspect
import logging
from collections import defaultdict
from typing import Any, Callable, Dict, List

logger = logging.getLogger("EventBus")


class EventBus:
    def __init__(self) -> None:
        self._subscribers: Dict[str, List[Callable[..., Any]]] = defaultdict(list)

    def subscribe(self, event_type: str, callback: Callable[..., Any]) -> None:
        if callback not in self._subscribers[event_type]:
            self._subscribers[event_type].append(callback)
            logger.debug(f"U shtua listener i ri për eventin: {event_type}")

    def unsubscribe(self, event_type: str, callback: Callable[..., Any]) -> None:
        if callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)
            logger.debug(f"U hoq listener-i për eventin: {event_type}")

    async def publish(self, event_type: str, data: Any = None) -> None:
        if event_type not in self._subscribers:
            return

        listeners = list(self._subscribers[event_type])
        coros = []

        for callback in listeners:
            try:
                if asyncio.iscoroutinefunction(callback):
                    coros.append(callback(data))
                else:
                    result = callback(data)
                    if inspect.isawaitable(result):
                        coros.append(result)
            except Exception as e:
                logger.error(f"Gabim te dëgjuesi për {event_type}: {e}")

        if coros:
            results = await asyncio.gather(*coros, return_exceptions=True)
            for res in results:
                if isinstance(res, Exception):
                    logger.error(
                        f"Gabim gjatë ekzekutimit të eventit asinkron {event_type}: {res}"
                    )
