import asyncio
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("StateManager")


class StateManager:
    def __init__(self) -> None:
        self._state: Dict[str, Any] = {}
        self._lock = asyncio.Lock()

    async def set(self, key: str, value: Any) -> None:
        async with self._lock:
            self._state[key] = value
            logger.debug(f"Gjendja u përditësua: {key} = {value}")

    async def get(self, key: str, default: Optional[Any] = None) -> Optional[Any]:
        async with self._lock:
            return self._state.get(key, default)

    async def has(self, key: str) -> bool:
        async with self._lock:
            return key in self._state

    async def get_all(self) -> Dict[str, Any]:
        async with self._lock:
            return dict(self._state)

    async def delete(self, key: str) -> bool:
        async with self._lock:
            if key in self._state:
                del self._state[key]
                logger.debug(f"U fshi çelësi nga gjendja: {key}")
                return True
            return False

    async def clear(self) -> None:
        async with self._lock:
            self._state.clear()
            logger.debug("Të gjitha çelësat u pastruan nga gjendja.")
