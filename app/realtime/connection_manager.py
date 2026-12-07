
from typing import Dict, Set

from fastapi import WebSocket


class ConnectionManager:
    """
    Manages WebSocket connections for QuickBasket merchants.

    Each merchant can have multiple active connections.
    Each connection can subscribe to multiple event channels.
    """

    def __init__(self):
        self.active_connections: Dict[
            str, Dict[WebSocket, Set[str]]
        ] = {}

    async def connect(
        self,
        merchant_id: str,
        websocket: WebSocket,
    ):
        merchant_id = str(merchant_id)

        if merchant_id not in self.active_connections:
            self.active_connections[merchant_id] = {}

        self.active_connections[merchant_id][websocket] = set()

    def disconnect(
        self,
        merchant_id: str,
        websocket: WebSocket,
    ):
        merchant_id = str(merchant_id)

        merchant_connections = self.active_connections.get(
            merchant_id
        )

        if merchant_connections is None:
            return

        merchant_connections.pop(websocket, None)

        if not merchant_connections:
            self.active_connections.pop(merchant_id, None)

    def subscribe(
        self,
        merchant_id: str,
        websocket: WebSocket,
        channel: str,
    ) -> bool:
        merchant_id = str(merchant_id)

        merchant_connections = self.active_connections.get(
            merchant_id
        )

        if merchant_connections is None:
            return False

        if websocket not in merchant_connections:
            return False

        merchant_connections[websocket].add(channel)

        return True

    def unsubscribe(
        self,
        merchant_id: str,
        websocket: WebSocket,
        channel: str,
    ) -> bool:
        merchant_id = str(merchant_id)

        merchant_connections = self.active_connections.get(
            merchant_id
        )

        if merchant_connections is None:
            return False

        if websocket not in merchant_connections:
            return False

        merchant_connections[websocket].discard(channel)

        return True

    async def send_to_merchant(
        self,
        merchant_id: str,
        channel: str,
        message: dict,
    ):
        merchant_id = str(merchant_id)

        merchant_connections = self.active_connections.get(
            merchant_id,
            {},
        )

        disconnected_connections = []

        for websocket, subscribed_channels in list(
            merchant_connections.items()
        ):
            if channel not in subscribed_channels:
                continue

            try:
                await websocket.send_json(message)

            except Exception:
                disconnected_connections.append(websocket)

        for websocket in disconnected_connections:
            self.disconnect(merchant_id, websocket)

    def is_merchant_connected(
        self,
        merchant_id: str,
    ) -> bool:
        merchant_id = str(merchant_id)

        return bool(
            self.active_connections.get(merchant_id)
        )

    def get_connection_count(
        self,
        merchant_id: str,
    ) -> int:
        merchant_id = str(merchant_id)

        return len(
            self.active_connections.get(merchant_id, {})
        )

    def get_subscribed_channels(
        self,
        merchant_id: str,
        websocket: WebSocket,
    ) -> Set[str]:
        merchant_id = str(merchant_id)

        merchant_connections = self.active_connections.get(
            merchant_id,
            {},
        )

        return set(
            merchant_connections.get(websocket, set())
        )


manager = ConnectionManager()
