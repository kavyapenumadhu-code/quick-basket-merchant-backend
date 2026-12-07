import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.merchant.grocery.dependencies import require_grocery_merchant
from app.merchant.common.auth.models import Merchant
from app.merchant.grocery.inventory.models import (
    GroceryCategory,
    GroceryProduct,
)
from app.merchant.grocery.offers.models import GroceryOffer
from app.merchant.grocery.offers.schemas import (
    GroceryOfferCreate,
    GroceryOfferUpdate,
)
from app.realtime.events import publish_merchant_event


router = APIRouter(
    prefix="/merchant/offers",
    tags=["Grocery Offers"]
)


async def publish_promotion_event_safely(
    merchant_id,
    resource_type,
    resource_id,
    data
):
    """
    Publish a promotion event after the database transaction commits.
    WebSocket delivery failure must not fail the REST request.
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


def offer_output(offer):
    return {
        "id": offer.id,
        "name": offer.name,
        "discountType": offer.discount_type,
        "value": float(offer.value),
        "appliesTo": offer.applies_to,
        "categoryId": offer.category_id,
        "productId": offer.product_id,
        "startsAt": offer.starts_at.isoformat(),
        "endsAt": offer.ends_at.isoformat(),
        "active": offer.active,
        "createdAt": (
            offer.created_at.isoformat()
            if offer.created_at else None
        )
    }


def validate_target(
    db,
    merchant_id,
    applies_to,
    category_id,
    product_id
):
    if applies_to == "category":
        category = db.query(GroceryCategory).filter(
            GroceryCategory.id == category_id,
            GroceryCategory.merchant_id == merchant_id,
            GroceryCategory.is_active.is_(True)
        ).first()

        if not category:
            raise HTTPException(
                status_code=404,
                detail="Grocery category not found"
            )

    if applies_to == "product":
        product = db.query(GroceryProduct).filter(
            GroceryProduct.id == product_id,
            GroceryProduct.merchant_id == merchant_id,
            GroceryProduct.is_active.is_(True)
        ).first()

        if not product:
            raise HTTPException(
                status_code=404,
                detail="Grocery product not found"
            )


def validate_offer_values(
    discount_type,
    value,
    starts_at,
    ends_at
):
    if ends_at < starts_at:
        raise HTTPException(
            status_code=422,
            detail="endsAt must be greater than or equal to startsAt"
        )

    value = Decimal(str(value))

    if value <= 0 or (
        discount_type == "percentage" and value > 100
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid discount value"
        )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED
)
async def create_offer(
    payload: GroceryOfferCreate,
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    validate_offer_values(
        payload.discountType,
        payload.value,
        payload.startsAt,
        payload.endsAt
    )

    validate_target(
        db,
        merchant.id,
        payload.appliesTo,
        payload.categoryId,
        payload.productId
    )

    offer = GroceryOffer(
        id=str(uuid.uuid4()),
        merchant_id=merchant.id,
        name=payload.name.strip(),
        discount_type=payload.discountType,
        value=payload.value,
        applies_to=payload.appliesTo,
        category_id=payload.categoryId,
        product_id=payload.productId,
        starts_at=payload.startsAt,
        ends_at=payload.endsAt,
        active=payload.active
    )

    db.add(offer)
    db.commit()
    db.refresh(offer)

    response = offer_output(offer)

    await publish_promotion_event_safely(
        merchant_id=merchant.id,
        resource_type="offer",
        resource_id=offer.id,
        data={
            "offerId": str(offer.id),
            "name": offer.name,
            "active": offer.active,
            "changeType": "created"
        }
    )

    return response


@router.get("")
def list_offers(
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    offers = db.query(GroceryOffer).filter(
        GroceryOffer.merchant_id == merchant.id
    ).order_by(
        GroceryOffer.created_at.desc()
    ).all()

    return {
        "count": len(offers),
        "offers": [offer_output(offer) for offer in offers]
    }


@router.patch("/{id}")
async def update_offer(
    id: str,
    payload: GroceryOfferUpdate,
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    offer = db.query(GroceryOffer).filter(
        GroceryOffer.id == id,
        GroceryOffer.merchant_id == merchant.id
    ).first()

    if not offer:
        raise HTTPException(
            status_code=404,
            detail="Offer not found"
        )

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update"
        )

    applies_to = updates.get(
        "appliesTo",
        offer.applies_to
    )

    category_id = updates.get(
        "categoryId",
        offer.category_id
    )

    product_id = updates.get(
        "productId",
        offer.product_id
    )

    discount_type = updates.get(
        "discountType",
        offer.discount_type
    )

    value = updates.get(
        "value",
        offer.value
    )

    starts_at = updates.get(
        "startsAt",
        offer.starts_at
    )

    ends_at = updates.get(
        "endsAt",
        offer.ends_at
    )

    if applies_to == "category" and not category_id:
        raise HTTPException(
            status_code=422,
            detail="categoryId is required for category offers"
        )

    if applies_to == "product" and not product_id:
        raise HTTPException(
            status_code=422,
            detail="productId is required for product offers"
        )

    if applies_to != "category":
        category_id = None

    if applies_to != "product":
        product_id = None

    validate_target(
        db,
        merchant.id,
        applies_to,
        category_id,
        product_id
    )

    validate_offer_values(
        discount_type,
        value,
        starts_at,
        ends_at
    )

    if "name" in updates:
        offer.name = updates["name"].strip()

    offer.discount_type = discount_type
    offer.value = value
    offer.applies_to = applies_to
    offer.category_id = category_id
    offer.product_id = product_id
    offer.starts_at = starts_at
    offer.ends_at = ends_at

    if "active" in updates:
        offer.active = updates["active"]

    db.commit()
    db.refresh(offer)

    response = offer_output(offer)

    await publish_promotion_event_safely(
        merchant_id=merchant.id,
        resource_type="offer",
        resource_id=offer.id,
        data={
            "offerId": str(offer.id),
            "name": offer.name,
            "active": offer.active,
            "changeType": "updated"
        }
    )

    return response


@router.delete("/{id}")
async def delete_offer(
    id: str,
    db: Session = Depends(get_db),
    merchant: Merchant = Depends(require_grocery_merchant)
):
    offer = db.query(GroceryOffer).filter(
        GroceryOffer.id == id,
        GroceryOffer.merchant_id == merchant.id
    ).first()

    if not offer:
        raise HTTPException(
            status_code=404,
            detail="Offer not found"
        )

    offer_id = str(offer.id)
    offer_name = offer.name

    db.delete(offer)
    db.commit()

    await publish_promotion_event_safely(
        merchant_id=merchant.id,
        resource_type="offer",
        resource_id=offer_id,
        data={
            "offerId": offer_id,
            "name": offer_name,
            "changeType": "deleted"
        }
    )

    return {"success": True}