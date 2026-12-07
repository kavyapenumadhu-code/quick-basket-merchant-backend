from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.merchant.common.auth.models import Merchant
from app.merchant.grocery.profile.schemas import MerchantProfileUpdate
from app.dependencies.auth import get_current_merchant


router = APIRouter(
    prefix="/merchant/profile",
    tags=["Grocery Profile"]
)


@router.get("/")
def get_merchant_profile(
    current_merchant: Merchant = Depends(get_current_merchant)
):
    return {
        "id": current_merchant.id,
        "username": current_merchant.email,
        "displayName": current_merchant.display_name,
        "ownerName": current_merchant.owner_name,
        "storeName": current_merchant.business_name,
        "businessName": current_merchant.business_name,
        "businessType": current_merchant.business_type,
        "merchantType": current_merchant.merchant_type,
        "userRole": current_merchant.user_role,
        "accountStatus": current_merchant.account_status,
        "email": current_merchant.email,
        "phone": current_merchant.phone,
        "photoUrl": current_merchant.photo_url,
        "tagline": current_merchant.tagline,
        "deliveryEstimate": current_merchant.delivery_estimate
    }


@router.patch("/")
def update_merchant_profile(
    payload: MerchantProfileUpdate,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(get_current_merchant)
):
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No profile fields provided for update"
        )

    field_mapping = {
        "displayName": "display_name",
        "phone": "phone",
        "photoUrl": "photo_url",
        "ownerName": "owner_name",
        "storeName": "business_name",
        "tagline": "tagline",
        "deliveryEstimate": "delivery_estimate"
    }

    if "phone" in update_data and update_data["phone"]:
        existing_phone = db.query(Merchant).filter(
            Merchant.phone == update_data["phone"],
            Merchant.id != current_merchant.id
        ).first()

        if existing_phone:
            raise HTTPException(
                status_code=409,
                detail="Phone number is already registered"
            )

    for api_field, value in update_data.items():
        db_field = field_mapping[api_field]
        setattr(current_merchant, db_field, value)

    try:
        db.commit()
        db.refresh(current_merchant)

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update merchant profile"
        )

    return {
        "message": "Merchant profile updated successfully.",
        "merchant": {
            "id": current_merchant.id,
            "username": current_merchant.email,
            "displayName": current_merchant.display_name,
            "ownerName": current_merchant.owner_name,
            "storeName": current_merchant.business_name,
            "businessName": current_merchant.business_name,
            "businessAddress": current_merchant.business_address,
            "businessType": current_merchant.business_type,
            "merchantType": current_merchant.merchant_type,
            "userRole": current_merchant.user_role,
            "accountStatus": current_merchant.account_status,
            "email": current_merchant.email,
            "phone": current_merchant.phone,
            "photoUrl": current_merchant.photo_url,
            "tagline": current_merchant.tagline,
            "deliveryEstimate": current_merchant.delivery_estimate
        }
    }