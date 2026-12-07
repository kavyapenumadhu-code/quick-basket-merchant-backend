
import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from sqlalchemy.orm import Session

from app.core.config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
)

from app.database.connection import get_db
from app.merchant.common.auth.models import Merchant


# --------------------------------------------------
# SECURITY CONFIGURATION
# --------------------------------------------------

security = HTTPBearer()


# --------------------------------------------------
# GET CURRENT AUTHENTICATED MERCHANT
# --------------------------------------------------

def get_current_merchant(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):

    token = credentials.credentials

    try:

        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        # Reject refresh tokens as access tokens.
        if payload.get("tokenType") == "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token cannot be used as an access token.",
            )

        merchant_id = (
            payload.get("merchantId")
            or payload.get("sub")
        )

        if not merchant_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: merchant ID missing.",
            )

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired.",
        )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )

    merchant = db.query(Merchant).filter(
        Merchant.id == merchant_id
    ).first()

    if not merchant:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Merchant account not found.",
        )

    return merchant


# --------------------------------------------------
# REQUIRE APPROVED MERCHANT
# --------------------------------------------------

def require_approved_merchant(
    current_merchant: Merchant = Depends(
        get_current_merchant
    ),
):

    if current_merchant.account_status != "APPROVED":

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your merchant account is not approved.",
        )

    return current_merchant
