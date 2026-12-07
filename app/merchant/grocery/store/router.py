
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from geoalchemy2.elements import WKTElement

from app.database.connection import get_db
from app.merchant.common.auth.models import Merchant
from app.merchant.grocery.store.models import MerchantDeliveryArea
from app.merchant.grocery.store.schemas import (
    StoreAvailabilityRequest,
    DeliveryAreaRequest,
)
from app.dependencies.auth import get_current_merchant


router = APIRouter(
    prefix="/merchant/store",
    tags=["Grocery Store"],
)


# --------------------------------------------------
# CONVERT GEOJSON POLYGON TO WKT
# --------------------------------------------------

def polygon_to_wkt(polygon: dict) -> str:
    """
    Convert GeoJSON Polygon coordinates into WKT.

    GeoJSON coordinate order:
        [longitude, latitude]

    WKT coordinate order:
        longitude latitude
    """

    rings = polygon["coordinates"]

    wkt_rings = []

    for ring in rings:
        positions = [
            f"{float(position[0])} {float(position[1])}"
            for position in ring
        ]

        wkt_rings.append(
            "(" + ", ".join(positions) + ")"
        )

    return "POLYGON(" + ", ".join(wkt_rings) + ")"


# --------------------------------------------------
# UPDATE MERCHANT DELIVERY AREA
# --------------------------------------------------

@router.put("/delivery-area")
def update_delivery_area(
    payload: DeliveryAreaRequest,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(get_current_merchant),
):

    # 1. Convert and validate polygon only when provided
    polygon_geometry = None

    if payload.deliveryPolygon is not None:

        polygon_wkt = polygon_to_wkt(
            payload.deliveryPolygon
        )

        polygon_geometry = WKTElement(
            polygon_wkt,
            srid=4326,
        )

        # 2. Validate polygon using PostGIS
        is_valid, validity_reason = db.query(
            func.ST_IsValid(polygon_geometry),
            func.ST_IsValidReason(polygon_geometry),
        ).one()

        if not is_valid:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Invalid delivery polygon: {validity_reason}"
                ),
            )

    # 3. Find existing delivery area
    delivery_area = db.query(
        MerchantDeliveryArea
    ).filter(
        MerchantDeliveryArea.merchant_id == current_merchant.id
    ).first()

    # 4. Create or update delivery area
    if delivery_area is None:

        delivery_area = MerchantDeliveryArea(
            id=uuid.uuid4(),
            merchant_id=current_merchant.id,
            lat=payload.lat,
            lng=payload.lng,
            delivery_radius_km=payload.deliveryRadiusKm,
            serviceable_postal_codes=payload.serviceablePostalCodes,
            delivery_polygon=polygon_geometry,
        )

        db.add(delivery_area)

    else:

        delivery_area.lat = payload.lat
        delivery_area.lng = payload.lng

        delivery_area.delivery_radius_km = (
            payload.deliveryRadiusKm
        )

        delivery_area.serviceable_postal_codes = (
            payload.serviceablePostalCodes
        )

        delivery_area.delivery_polygon = polygon_geometry

    # 5. Save changes
    try:
        db.commit()
        db.refresh(delivery_area)

    except Exception:
        db.rollback()
        raise

    # 6. Return updated delivery area
    return {
        "success": True,
        "message": "Delivery area updated successfully",
        "deliveryArea": {
            "lat": delivery_area.lat,
            "lng": delivery_area.lng,
            "deliveryRadiusKm": delivery_area.delivery_radius_km,
            "serviceablePostalCodes": (
                delivery_area.serviceable_postal_codes
            ),
            "deliveryPolygon": payload.deliveryPolygon,
        },
        "serviceable": True,
    }


# --------------------------------------------------
# UPDATE STORE AVAILABILITY
# --------------------------------------------------

@router.patch("/availability")
def update_store_availability(
    payload: StoreAvailabilityRequest,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(get_current_merchant),
):

    if current_merchant.merchant_type not in [
        "RETAIL_STORE",
        "DARK_STORE",
    ]:
        raise HTTPException(
            status_code=403,
            detail=(
                "This endpoint is currently available only "
                "for grocery merchants"
            ),
        )

    current_merchant.is_open = payload.isOpen

    if payload.isOpen:
        current_merchant.pause_reason = None
    else:
        current_merchant.pause_reason = payload.pauseReason

    try:
        db.commit()
        db.refresh(current_merchant)

    except Exception:
        db.rollback()
        raise

    return {
        "success": True,
        "message": (
            "Store is now open for orders"
            if current_merchant.is_open
            else "Store has been paused"
        ),
        "availability": {
            "isOpen": current_merchant.is_open,
            "pauseReason": current_merchant.pause_reason,
        },
    }
