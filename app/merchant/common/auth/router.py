
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.connection import get_db

from app.merchant.common.auth.schemas import (
    MerchantRegister,
    MerchantLogin
)

from app.merchant.common.auth.service import (
    register_merchant,
    login_merchant
)


# --------------------------------------------------
# MERCHANT AUTHENTICATION ROUTER
# Shared by Grocery and Restaurant
# --------------------------------------------------

router = APIRouter(
    prefix="/merchant/auth",
    tags=["Merchant Authentication"]
)


# --------------------------------------------------
# MERCHANT REGISTRATION
# POST /api/v1/merchant/auth/register
# --------------------------------------------------

@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED
)
def register_merchant_api(
    payload: MerchantRegister,
    db: Session = Depends(get_db)
):
    return register_merchant(
        payload=payload,
        db=db
    )


# --------------------------------------------------
# MERCHANT LOGIN
# POST /api/v1/merchant/auth/login
# --------------------------------------------------

@router.post("/login")
def login_merchant_api(
    payload: MerchantLogin,
    db: Session = Depends(get_db)
):
    return login_merchant(
        payload=payload,
        db=db
    )
