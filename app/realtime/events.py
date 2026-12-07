
from datetime import datetime, timezone
from uuid import uuid4

from app.realtime.connection_manager import manager


EVENT_CHANNELS = {
    "order.created": "merchant.orders",
    "order.status.updated": "merchant.orders",
    "order.updated": "merchant.orders",

    "catalog.product.updated": "merchant.catalog",

    "inventory.product.updated": "merchant.inventory",

    "promotion.updated": "merchant.promotions",
}


async def publish_merchant_event(
    merchant_id: str,
    event_name: str,
    resource_type: str,
    resource_id: str,
    data: dict,
):
    channel = EVENT_CHANNELS.get(event_name)

    if not channel:
        raise ValueError(f"Unsupported event: {event_name}")

    message = {
        "type": "event",
        "event": event_name,
        "eventId": f"evt_{uuid4().hex}",
        "occurredAt": datetime.now(timezone.utc).isoformat(),
        "version": 1,
        "resource": {
            "type": resource_type,
            "id": str(resource_id),
        },
        "data": data,
    }

    await manager.send_to_merchant(
        merchant_id=merchant_id,
        channel=channel,
        message=message,
    )
