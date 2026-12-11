import asyncio
import json
import logging
from typing import Any, Dict, Set

import websockets
from websockets.server import WebSocketServerProtocol

logger = logging.getLogger("DebuggingCore")


class UIBridgeServer:
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.connected_clients: Set[WebSocketServerProtocol] = set()

    async def register(self, websocket: WebSocketServerProtocol) -> None:
        self.connected_clients.add(websocket)
        logger.info(f"Klient i ri u lidh nga UI: {websocket.remote_address}")

    async def unregister(self, websocket: WebSocketServerProtocol) -> None:
        self.connected_clients.discard(websocket)
        logger.info("Klienti u shkëput nga UI.")

    async def broadcast(self, message: Dict[str, Any]) -> None:
        if not self.connected_clients:
            return

        payload = json.dumps(message)
        clients = list(self.connected_clients)
        results = await asyncio.gather(
            *[client.send(payload) for client in clients],
            return_exceptions=True,
        )

        for client, result in zip(clients, results):
            if isinstance(result, Exception):
                logger.warning(f"Dështoi dërgimi te një klient UI; po hiqet: {result}")
                self.connected_clients.discard(client)

    async def handler(self, websocket: WebSocketServerProtocol) -> None:
        await self.register(websocket)
        try:
            async for raw_message in websocket:
                try:
                    data = json.loads(raw_message)
                except json.JSONDecodeError:
                    logger.warning("U pranua mesazh jo-JSON nga UI.")
                    await websocket.send(
                        json.dumps({"status": "error", "message": "Invalid JSON payload"})
                    )
                    continue

                logger.info(f"Mesazh i marrë nga UI: {data}")
                await websocket.send(json.dumps({"status": "received", "data": data}))
        except websockets.exceptions.ConnectionClosed:
            logger.info("Lidhja WebSocket u mbyll nga klienti.")
        except Exception as e:
            logger.error(f"Gabim i papritur në WebSocket handler: {e}")
        finally:
            await self.unregister(websocket)

    async def start(self) -> None:
        async with websockets.serve(self.handler, self.host, self.port):
            logger.info(f"WebSocket Bridge Server po dëgjon në ws://{self.host}:{self.port}")
            await asyncio.Future()
