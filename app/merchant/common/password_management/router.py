
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import require_approved_merchant

from app.merchant.common.auth.models import Merchant

from app.merchant.common.password_management.schemas import (
    ForgotPasswordRequest,
    ResetPasswordRequest,
    ChangePasswordRequest,
    RefreshTokenRequest,
)

from app.merchant.common.password_management.service import (
    forgot_password,
    reset_password,
    change_password,
    refresh_merchant_token,
)


# --------------------------------------------------
# ROUTER CONFIGURATION
# --------------------------------------------------

router = APIRouter(
    prefix="/merchant/auth",
    tags=["Merchant Password Management"],
)


# --------------------------------------------------
# FORGOT PASSWORD
# --------------------------------------------------

@router.post("/forgot-password")
def forgot_password_endpoint(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    return forgot_password(
        identifier=payload.identifier,
        db=db,
    )


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

@router.post("/reset-password")
def reset_password_endpoint(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    return reset_password(
        token=payload.token,
        password=payload.password,
        db=db,
    )


# --------------------------------------------------
# CHANGE PASSWORD
# --------------------------------------------------

@router.post("/password")
def change_password_endpoint(
    payload: ChangePasswordRequest,
    current_merchant: Merchant = Depends(
        require_approved_merchant
    ),
    db: Session = Depends(get_db),
):
    return change_password(
        merchant_id=str(current_merchant.id),
        current_password=payload.currentPassword,
        new_password=payload.newPassword,
        db=db,
    )


# --------------------------------------------------
# REFRESH TOKEN
# --------------------------------------------------

@router.post("/refresh")
def refresh_token_endpoint(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
):
    return refresh_merchant_token(
        refresh_token=payload.refreshToken,
        db=db,
    )
