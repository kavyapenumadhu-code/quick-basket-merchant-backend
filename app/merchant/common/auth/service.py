
from sqlalchemy.orm import Session
from sqlalchemy import or_

from fastapi import HTTPException, status

from app.merchant.common.auth.models import Merchant
from app.merchant.common.auth.schemas import (
    MerchantRegister,
    MerchantLogin
)

from app.core.security import (
    hash_password,
    verify_password
)

from app.merchant.common.password_management.service import (
    create_token_pair
)


# --------------------------------------------------
# BUSINESS CLASSIFICATION
# --------------------------------------------------

MERCHANT_CLASSIFICATION = {
    "RETAIL_STORE": "GROCERY",
    "DARK_STORE": "GROCERY",
    "RESTAURANT": "RESTAURANT"
}


# --------------------------------------------------
# COMMON MERCHANT RESPONSE
# --------------------------------------------------

def merchant_response(merchant: Merchant):

    return {
        "merchantId": merchant.id,
        "businessName": merchant.business_name,
        "businessAddress": merchant.business_address,
        "businessType": merchant.business_type,
        "merchantType": merchant.merchant_type,
        "userRole": merchant.user_role,
        "permissions": merchant.permissions or [],
        "accountStatus": merchant.account_status,
        "outletIds": merchant.outlet_ids or [],
        "displayName": merchant.display_name,
        "ownerName": merchant.owner_name,
        "email": merchant.email,
        "phone": merchant.phone
    }


# --------------------------------------------------
# MERCHANT REGISTRATION SERVICE
# --------------------------------------------------

def register_merchant(
    payload: MerchantRegister,
    db: Session
):

    # 1. Validate merchant type
    merchant_type = payload.merchantType.upper()

    expected_business_type = MERCHANT_CLASSIFICATION.get(
        merchant_type
    )

    if expected_business_type is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "Invalid merchantType. Allowed values: "
                "RETAIL_STORE, DARK_STORE, RESTAURANT."
            )
        )

    # 2. Validate business type
    business_type = payload.businessType.upper()

    if business_type != expected_business_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Invalid businessType for {merchant_type}. "
                f"Expected {expected_business_type}."
            )
        )

    # 3. Resolve business name
    business_name = (
        payload.businessName
        or payload.storeName
    )

    if not business_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="businessName or storeName is required."
        )

    # 4. Check duplicate email or phone
    existing_merchant = db.query(Merchant).filter(
        or_(
            Merchant.email == str(payload.email),
            Merchant.phone == payload.phone
        )
    ).first()

    if existing_merchant:

        if existing_merchant.email == str(payload.email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already registered."
            )

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number is already registered."
        )

    # 5. Assign initial role
    if merchant_type == "RESTAURANT":
        user_role = "RESTAURANT_MANAGER"
    else:
        user_role = "MERCHANT_OWNER"

    # 6. Hash password
    hashed_password = hash_password(payload.password)

    # 7. Create merchant record
    merchant = Merchant(
        owner_name=payload.ownerName,
        business_name=business_name,
        business_address=payload.businessAddress,
        document_ref=payload.documentRef,

        merchant_type=merchant_type,
        business_type=business_type,

        email=str(payload.email),
        phone=payload.phone,
        password_hash=hashed_password,

        user_role=user_role,
        account_status="PENDING_VERIFICATION",

        permissions=[],
        outlet_ids=[],
        display_name=payload.ownerName
    )

    # 8. Save merchant
    try:
        db.add(merchant)
        db.commit()
        db.refresh(merchant)

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Merchant registration failed."
        )

    # 9. Return response
    return {
        "status": "PENDING_VERIFICATION",
        "message": (
            "Merchant registration application submitted successfully."
        ),
        "merchant": merchant_response(merchant)
    }


# --------------------------------------------------
# MERCHANT LOGIN SERVICE
# --------------------------------------------------

def login_merchant(
    payload: MerchantLogin,
    db: Session
):

    # 1. Find merchant using email
    merchant = db.query(Merchant).filter(
        Merchant.email == payload.username
    ).first()

    # 2. Validate username and password
    if not merchant or not verify_password(
        payload.password,
        merchant.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password."
        )

    # 3. Validate account status
    if merchant.account_status == "PENDING_VERIFICATION":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your merchant account is awaiting verification."
        )

    if merchant.account_status == "REJECTED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your merchant registration has been rejected."
        )

    if merchant.account_status == "SUSPENDED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your merchant account is suspended."
        )

    if merchant.account_status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Merchant account is not approved."
        )

    # 4. Generate access token and refresh token
    tokens = create_token_pair(merchant, db)

    # 5. Return login response
    return {
        "accessToken": tokens["accessToken"],
        "refreshToken": tokens["refreshToken"],
        "merchant": merchant_response(merchant)
    }
