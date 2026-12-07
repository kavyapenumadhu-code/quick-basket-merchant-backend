
import uuid
import re
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.merchant.grocery.dependencies import require_grocery_merchant
from app.merchant.common.auth.models import Merchant
from app.merchant.grocery.coupons.models import GroceryCoupon
from app.merchant.grocery.coupons.schemas import (
    GroceryCouponCreate,
    GroceryCouponUpdate,
)
from app.realtime.events import publish_merchant_event


router = APIRouter(
    prefix="/merchant/coupons",
    tags=["Grocery Coupons"]
)


async def publish_promotion_event_safely(
    merchant_id,
    resource_type,
    resource_id,
    data
):
    """
    Publish promotion event after database commit.
    WebSocket failure must not fail the REST request.
    """
    try:
        await publish_merchant_event(
            merchant_id=str(merchant_id),
            event_name="promotion.updated",
            resource_type=resource_type,
            resource_id=str(resource_id),
            data=data
        )
    except Exception as error:
        print(
            f"WebSocket promotion event publishing failed: {error}"
        )


def coupon_output(coupon):
    return {
        "id": coupon.id,
        "code": coupon.code,
        "discountType": coupon.discount_type,
        "value": float(coupon.value),
        "minOrderValue": float(coupon.min_order_value),
        "usageLimit": coupon.usage_limit,
        "startsAt": coupon.starts_at.isoformat(),
        "endsAt": coupon.ends_at.isoformat(),
        "active": coupon.active,
        "createdAt": (
            coupon.created_at.isoformat()
            if coupon.created_at else None
        )
    }


def validate_coupon_values(
    discount_type,
    value,
    min_order,
    starts_at,
    ends_at
):
    value = Decimal(str(value))
    min_order = Decimal(str(min_order))

    if ends_at < starts_at:
        raise HTTPException(
            status_code=422,
            detail="endsAt must be greater than or equal to startsAt"
        )

    if value <= 0 or (
        discount_type == "percentage" and value > 100
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid discount value"
        )

    if min_order < 0:
        raise HTTPException(
            status_code=422,
            detail="minOrderValue cannot be negative"
        )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED
)
async def create_coupon(
    payload: GroceryCouponCreate,
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    code = payload.code.upper()

    existing = db.query(GroceryCoupon).filter(
        GroceryCoupon.merchant_id == merchant.id,
        GroceryCoupon.code == code
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Coupon code already exists"
        )

    validate_coupon_values(
        payload.discountType,
        payload.value,
        payload.minOrderValue,
        payload.startsAt,
        payload.endsAt
    )

    coupon = GroceryCoupon(
        id=str(uuid.uuid4()),
        merchant_id=merchant.id,
        code=code,
        discount_type=payload.discountType,
        value=payload.value,
        min_order_value=payload.minOrderValue,
        usage_limit=payload.usageLimit,
        starts_at=payload.startsAt,
        ends_at=payload.endsAt,
        active=payload.active
    )

    db.add(coupon)
    db.commit()
    db.refresh(coupon)

    response = coupon_output(coupon)

    await publish_promotion_event_safely(
        merchant_id=merchant.id,
        resource_type="coupon",
        resource_id=coupon.id,
        data={
            "couponId": str(coupon.id),
            "code": coupon.code,
            "active": coupon.active,
            "changeType": "created"
        }
    )

    return response


@router.get("")
def list_coupons(
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    coupons = db.query(GroceryCoupon).filter(
        GroceryCoupon.merchant_id == merchant.id
    ).order_by(
        GroceryCoupon.created_at.desc()
    ).all()

    return {
        "count": len(coupons),
        "coupons": [
            coupon_output(coupon)
            for coupon in coupons
        ]
    }


@router.patch("/{id}")
async def update_coupon(
    id: str,
    payload: GroceryCouponUpdate,
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    coupon = db.query(GroceryCoupon).filter(
        GroceryCoupon.id == id,
        GroceryCoupon.merchant_id == merchant.id
    ).first()

    if not coupon:
        raise HTTPException(
            status_code=404,
            detail="Coupon not found"
        )

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update"
        )

    code = updates.get("code", coupon.code)

    if code is not None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", code):
            raise HTTPException(
                status_code=422,
                detail="Invalid coupon code"
            )

        code = code.upper()

        duplicate = db.query(GroceryCoupon).filter(
            GroceryCoupon.merchant_id == merchant.id,
            GroceryCoupon.code == code,
            GroceryCoupon.id != coupon.id
        ).first()

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="Coupon code already exists"
            )

    discount_type = updates.get(
        "discountType",
        coupon.discount_type
    )

    value = updates.get("value", coupon.value)

    min_order = updates.get(
        "minOrderValue",
        coupon.min_order_value
    )

    starts_at = updates.get(
        "startsAt",
        coupon.starts_at
    )

    ends_at = updates.get(
        "endsAt",
        coupon.ends_at
    )

    validate_coupon_values(
        discount_type,
        value,
        min_order,
        starts_at,
        ends_at
    )

    coupon.code = code
    coupon.discount_type = discount_type
    coupon.value = value
    coupon.min_order_value = min_order
    coupon.starts_at = starts_at
    coupon.ends_at = ends_at

    if "usageLimit" in updates:
        coupon.usage_limit = updates["usageLimit"]

    if "active" in updates:
        coupon.active = updates["active"]

    db.commit()
    db.refresh(coupon)

    response = coupon_output(coupon)

    await publish_promotion_event_safely(
        merchant_id=merchant.id,
        resource_type="coupon",
        resource_id=coupon.id,
        data={
            "couponId": str(coupon.id),
            "code": coupon.code,
            "active": coupon.active,
            "changeType": "updated"
        }
    )

    return response


@router.delete("/{id}")
async def delete_coupon(
    id: str,
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    coupon = db.query(GroceryCoupon).filter(
        GroceryCoupon.id == id,
        GroceryCoupon.merchant_id == merchant.id
    ).first()

    if not coupon:
        raise HTTPException(
            status_code=404,
            detail="Coupon not found"
        )

    coupon_id = str(coupon.id)
    coupon_code = coupon.code

    db.delete(coupon)
    db.commit()

    await publish_promotion_event_safely(
        merchant_id=merchant.id,
        resource_type="coupon",
        resource_id=coupon_id,
        data={
            "couponId": coupon_id,
            "code": coupon_code,
            "changeType": "deleted"
        }
    )

    return {"success": True}
