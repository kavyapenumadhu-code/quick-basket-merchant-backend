
import uuid
import hashlib
import json

from typing import Optional, Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Header,
    status,
)

from fastapi.encoders import jsonable_encoder

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db

from app.merchant.grocery.orders.models import (
    MerchantOrder,
    MerchantOrderItem,
    MerchantOrderIdempotency,
)

from app.merchant.grocery.orders.schemas import (
    OrderStatusUpdate,
    OrderItemAvailabilityUpdate,
)

from app.merchant.grocery.dependencies import require_grocery_merchant

from app.realtime.events import publish_merchant_event


router = APIRouter(
    prefix="/merchant/orders",
    tags=["Grocery Orders"],
)


OrderStatusFilter = Literal[
    "new",
    "accepted",
    "preparing",
    "ready_for_pickup",
    "cancelled",
    "handed_off",
]


ALLOWED_TRANSITIONS = {
    "new": ["accepted", "cancelled"],
    "accepted": ["preparing", "cancelled"],
    "preparing": ["ready_for_pickup", "cancelled"],
    "ready_for_pickup": [],
    "cancelled": [],
    "handed_off": [],
}


# --------------------------------------------------
# 1. BUILD ORDER RESPONSE
# --------------------------------------------------

def order_output(order: MerchantOrder, db: Session):

    items = (
        db.query(MerchantOrderItem)
        .filter(MerchantOrderItem.order_id == order.id)
        .all()
    )

    return {
        "id": order.id,
        "orderNumber": order.order_number,
        "status": order.status,
        "createdAt": (
            order.created_at.isoformat()
            if order.created_at else None
        ),
        "phone": order.phone,
        "paymentStatus": order.payment_status,
        "subtotal": float(order.subtotal or 0),
        "total": float(order.total or 0),
        "deliveryAddress": order.delivery_address,
        "items": [
            {
                "id": item.id,
                "name": item.name,
                "quantity": float(item.quantity),
                "unit": item.unit,
                "price": float(item.price),
                "availability": item.availability,
            }
            for item in items
        ],
    }


# --------------------------------------------------
# 2. GET MERCHANT ORDER
# --------------------------------------------------

def get_merchant_order(
    db: Session,
    order_id: str,
    merchant_id: str,
):

    order = (
        db.query(MerchantOrder)
        .filter(
            MerchantOrder.id == order_id,
            MerchantOrder.merchant_id == merchant_id,
        )
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    return order


# --------------------------------------------------
# 3. GENERATE REQUEST HASH
# --------------------------------------------------

def generate_order_request_hash(
    action: str,
    order_id: str,
    request_data: dict,
) -> str:

    payload = {
        "action": action,
        "order_id": order_id,
        "request": request_data,
    }

    canonical_json = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_json.encode("utf-8")
    ).hexdigest()


# --------------------------------------------------
# 4. FIND EXISTING IDEMPOTENCY RECORD
# --------------------------------------------------

def get_order_idempotency_record(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
):

    return (
        db.query(MerchantOrderIdempotency)
        .filter(
            MerchantOrderIdempotency.merchant_id == merchant_id,
            MerchantOrderIdempotency.idempotency_key == idempotency_key,
        )
        .first()
    )


# --------------------------------------------------
# 5. CHECK EXISTING REQUEST
# --------------------------------------------------

def check_order_idempotency(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
    request_hash: str,
):

    existing = get_order_idempotency_record(
        db,
        merchant_id,
        idempotency_key,
    )

    if existing:

        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Idempotency-Key was already used "
                    "with a different request."
                ),
            )

        return existing.response_json

    return None


# --------------------------------------------------
# 6. SAVE IDEMPOTENCY RECORD
# --------------------------------------------------

def save_order_idempotency(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
    order_id: str,
    request_hash: str,
    response_data: dict,
):

    record = MerchantOrderIdempotency(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        idempotency_key=idempotency_key,
        order_id=order_id,
        request_hash=request_hash,
        response_json=response_data,
    )

    db.add(record)


# --------------------------------------------------
# 7. HANDLE IDEMPOTENCY DATABASE CONFLICT
# --------------------------------------------------

def handle_order_idempotency_integrity_error(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
    request_hash: str,
):

    db.rollback()

    existing = get_order_idempotency_record(
        db,
        merchant_id,
        idempotency_key,
    )

    if existing:

        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Idempotency-Key was already used "
                    "with a different request."
                ),
            )

        return existing.response_json

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unable to process order status request.",
    )


# --------------------------------------------------
# 8. GET ALL MERCHANT ORDERS
# --------------------------------------------------

@router.get(
    "/",
    summary="Get merchant orders",
    description="Retrieve all merchant orders or filter them by order status.",
)
def get_orders(
    status_filter: Optional[OrderStatusFilter] = Query(
        default=None,
        alias="status",
        description="Select order status from dropdown",
    ),
    db: Session = Depends(get_db),
    merchant=Depends(require_grocery_merchant),
):

    query = db.query(MerchantOrder).filter(
        MerchantOrder.merchant_id == merchant.id
    )

    if status_filter is not None:
        query = query.filter(
            MerchantOrder.status == status_filter
        )

    orders = (
        query
        .order_by(MerchantOrder.created_at.desc())
        .all()
    )

    return [
        order_output(order, db)
        for order in orders
    ]


# --------------------------------------------------
# 9. GET ORDER DETAILS
# --------------------------------------------------

@router.get(
    "/{orderId}",
    summary="Get order details",
)
def get_order_details(
    orderId: str,
    db: Session = Depends(get_db),
    merchant=Depends(require_grocery_merchant),
):

    order = get_merchant_order(
        db,
        orderId,
        merchant.id,
    )

    return order_output(order, db)


# --------------------------------------------------
# 10. UPDATE ORDER STATUS WITH IDEMPOTENCY
# --------------------------------------------------

@router.patch(
    "/{orderId}/status",
    summary="Update order status",
)
async def update_order_status(
    orderId: str,
    payload: OrderStatusUpdate,

    idempotency_key: uuid.UUID = Header(
        ...,
        alias="Idempotency-Key",
    ),

    db: Session = Depends(get_db),
    merchant=Depends(require_grocery_merchant),
):

    key = str(idempotency_key)

    # 1. Generate request hash

    request_hash = generate_order_request_hash(
        action="update_order_status",
        order_id=orderId,
        request_data=payload.model_dump(mode="json"),
    )

    # 2. Check for previously processed request

    previous_response = check_order_idempotency(
        db,
        str(merchant.id),
        key,
        request_hash,
    )

    if previous_response is not None:
        return previous_response

    # 3. Lock order row to prevent concurrent updates

    order = (
        db.query(MerchantOrder)
        .filter(
            MerchantOrder.id == orderId,
            MerchantOrder.merchant_id == merchant.id,
        )
        .with_for_update()
        .first()
    )

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )

    # 4. Recheck after acquiring the lock

    previous_response = check_order_idempotency(
        db,
        str(merchant.id),
        key,
        request_hash,
    )

    if previous_response is not None:
        return previous_response

    # 5. Validate status transition

    old_status = order.status

    allowed = ALLOWED_TRANSITIONS.get(
        order.status,
        [],
    )

    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Cannot change order status from "
                f"{order.status} to {payload.status}"
            ),
        )

    # 6. Validate preparation time

    if (
        payload.status == "accepted"
        and payload.estimatedPreparationMinutes is None
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "estimatedPreparationMinutes is required "
                "when accepting an order"
            ),
        )

    # 7. Update order

    order.status = payload.status

    if payload.status == "accepted":
        order.estimated_preparation_minutes = (
            payload.estimatedPreparationMinutes
        )

    if payload.status == "cancelled":
        order.cancellation_reason = (
            payload.cancellationReason
        )

    try:

        # 8. Flush order changes

        db.flush()

        # 9. Build response

        response_data = jsonable_encoder(
            order_output(order, db)
        )

        # 10. Save idempotency record

        save_order_idempotency(
            db=db,
            merchant_id=str(merchant.id),
            idempotency_key=key,
            order_id=str(order.id),
            request_hash=request_hash,
            response_data=response_data,
        )

        # 11. Commit order and idempotency record together

        db.commit()

    except IntegrityError:

        return handle_order_idempotency_integrity_error(
            db,
            str(merchant.id),
            key,
            request_hash,
        )

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update order status",
        )

    # 12. Publish WebSocket event only after first successful update

    try:

        await publish_merchant_event(
            merchant_id=str(merchant.id),
            event_name="order.status.updated",
            resource_type="order",
            resource_id=str(order.id),
            data={
                "orderId": str(order.id),
                "status": order.status,
                "previousStatus": old_status,
            },
        )

    except Exception as error:

        print(
            f"WebSocket event publishing failed: {error}"
        )

    return response_data


# --------------------------------------------------
# 11. UPDATE ORDER ITEM AVAILABILITY
# --------------------------------------------------

@router.patch(
    "/{orderId}/items/{itemId}",
    summary="Mark order item unavailable",
)
async def update_order_item_availability(
    orderId: str,
    itemId: str,
    payload: OrderItemAvailabilityUpdate,
    db: Session = Depends(get_db),
    merchant=Depends(require_grocery_merchant),
):

    order = get_merchant_order(
        db,
        orderId,
        merchant.id,
    )

    if order.status not in [
        "new",
        "accepted",
        "preparing",
    ]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cannot update item availability "
                "after order preparation"
            ),
        )

    item = (
        db.query(MerchantOrderItem)
        .filter(
            MerchantOrderItem.id == itemId,
            MerchantOrderItem.order_id == order.id,
        )
        .first()
    )

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order item not found",
        )

    item.availability = payload.availability

    try:

        db.commit()
        db.refresh(item)

    except Exception:

        db.rollback()

        raise

    try:

        await publish_merchant_event(
            merchant_id=str(merchant.id),
            event_name="order.updated",
            resource_type="order",
            resource_id=str(order.id),
            data={
                "orderId": str(order.id),
                "changeType": "item_availability",
                "itemId": str(item.id),
                "availability": item.availability,
            },
        )

    except Exception as error:

        print(
            f"WebSocket event publishing failed: {error}"
        )

    return {
        "message": "Order item marked unavailable",
        "orderId": order.id,
        "itemId": item.id,
        "availability": item.availability,
    }
