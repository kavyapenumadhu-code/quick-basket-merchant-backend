
import hashlib
import logging
import os
import secrets
import smtplib
import uuid

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import jwt

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
)

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)

from app.merchant.common.auth.models import Merchant

from app.merchant.common.password_management.models import (
    MerchantPasswordReset,
    MerchantRefreshSession,
)


# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logger = logging.getLogger(__name__)


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

RESET_OTP_EXPIRE_MINUTES = 10
REFRESH_TOKEN_EXPIRE_DAYS = 30


# --------------------------------------------------
# COMMON UTILITIES
# --------------------------------------------------

def utc_now():
    return datetime.now(timezone.utc)


def hash_token(token: str):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# --------------------------------------------------
# SEND PASSWORD RESET OTP
# --------------------------------------------------

def send_reset_otp(email: str, otp: str):

    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = os.getenv("SMTP_USERNAME")
    smtp_password = os.getenv("SMTP_PASSWORD")
    from_email = os.getenv("SMTP_FROM_EMAIL")
    smtp_use_ssl = os.getenv(
        "SMTP_USE_SSL", "false"
    ).lower() == "true"

    # Validate SMTP configuration
    if not all([
        smtp_host,
        smtp_username,
        smtp_password,
        from_email,
    ]):
        logger.error("SMTP configuration is incomplete.")

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password recovery email service is not configured.",
        )

    message = EmailMessage()

    message["Subject"] = "QuickBasket Merchant Password Reset"
    message["From"] = from_email
    message["To"] = email

    message.set_content(
        f"Hello,\n\n"
        f"Your QuickBasket merchant password reset OTP is: {otp}\n\n"
        f"This OTP expires in {RESET_OTP_EXPIRE_MINUTES} minutes.\n\n"
        "If you did not request this password reset, "
        "please ignore this email.\n\n"
        "Regards,\n"
        "QuickBasket Team"
    )

    try:

        if smtp_use_ssl:

            # SMTP SSL connection (usually port 465)
            with smtplib.SMTP_SSL(
                smtp_host,
                smtp_port,
                timeout=20,
            ) as server:

                server.login(
                    smtp_username,
                    smtp_password,
                )

                server.send_message(message)

        else:

            # SMTP STARTTLS connection (usually port 587)
            with smtplib.SMTP(
                smtp_host,
                smtp_port,
                timeout=20,
            ) as server:

                server.ehlo()
                server.starttls()
                server.ehlo()

                server.login(
                    smtp_username,
                    smtp_password,
                )

                server.send_message(message)

        logger.info(
            "Password reset email sent successfully."
        )

    except Exception as exc:

        # Do not log the OTP, password, or SMTP credentials.
        logger.exception(
            "SMTP email delivery failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to send password recovery email.",
        )


# --------------------------------------------------
# CREATE REFRESH TOKEN
# --------------------------------------------------

def create_refresh_token(
    merchant: Merchant,
    db: Session,
    commit: bool = True,
):

    now = utc_now()

    jti = str(uuid.uuid4())

    expires_at = now + timedelta(
        days=REFRESH_TOKEN_EXPIRE_DAYS
    )

    payload = {
        "sub": str(merchant.id),
        "merchantId": str(merchant.id),
        "tokenType": "refresh",
        "jti": jti,
        "iat": now,
        "exp": expires_at,
    }

    token = jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    refresh_session = MerchantRefreshSession(
        merchant_id=str(merchant.id),
        jti=jti,
        token_hash=hash_token(token),
        expires_at=expires_at,
    )

    db.add(refresh_session)

    if commit:
        db.commit()

    return token


# --------------------------------------------------
# CREATE ACCESS AND REFRESH TOKEN PAIR
# --------------------------------------------------

def create_token_pair(
    merchant: Merchant,
    db: Session,
):

    access_token = create_access_token({
        "sub": str(merchant.id),
        "merchantId": str(merchant.id),
        "businessType": merchant.business_type,
        "merchantType": merchant.merchant_type,
        "userRole": merchant.user_role,
    })

    refresh_token = create_refresh_token(
        merchant,
        db,
        commit=False,
    )

    db.commit()

    return {
        "accessToken": access_token,
        "refreshToken": refresh_token,
    }


# --------------------------------------------------
# FORGOT PASSWORD
# --------------------------------------------------

def forgot_password(
    identifier: str,
    db: Session,
):

    # Find merchant using registered email.
    merchant = db.query(Merchant).filter(
        Merchant.email == identifier.strip()
    ).first()

    # Do not reveal whether an account exists.
    generic_response = {
        "success": True,
        "message": (
            "If the account exists, password reset instructions "
            "have been sent."
        ),
    }

    if not merchant:
        return generic_response

    now = utc_now()

    try:

        # Invalidate previous unused OTP requests.
        previous_requests = db.query(
            MerchantPasswordReset
        ).filter(
            MerchantPasswordReset.merchant_id == merchant.id,
            MerchantPasswordReset.used_at.is_(None),
        ).all()

        for request in previous_requests:
            request.used_at = now

        # Generate six-digit OTP.
        otp = f"{secrets.randbelow(1000000):06d}"

        reset_record = MerchantPasswordReset(
            merchant_id=str(merchant.id),
            otp_hash=hash_password(otp),
            expires_at=(
                now + timedelta(
                    minutes=RESET_OTP_EXPIRE_MINUTES
                )
            ),
        )

        db.add(reset_record)

        db.flush()

        # Send OTP to registered email.
        send_reset_otp(
            merchant.email,
            otp,
        )

        db.commit()

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()

        logger.exception(
            "Unable to process password reset request."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process password reset request.",
        )

    return generic_response


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

def reset_password(
    token: str,
    password: str,
    db: Session,
):

    now = utc_now()

    # Get all active, unexpired OTP records.
    # Lock candidate rows while verifying and consuming.
    reset_records = db.query(
        MerchantPasswordReset
    ).filter(
        MerchantPasswordReset.used_at.is_(None),
        MerchantPasswordReset.expires_at > now,
    ).order_by(
        MerchantPasswordReset.created_at.desc()
    ).with_for_update().all()

    # Match submitted OTP against valid records.
    matched_record = None

    for reset_record in reset_records:

        if verify_password(
            token,
            reset_record.otp_hash,
        ):
            matched_record = reset_record
            break

    if not matched_record:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    merchant = db.query(Merchant).filter(
        Merchant.id == matched_record.merchant_id
    ).first()

    if not merchant:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password reset request.",
        )

    try:

        # Update merchant password.
        merchant.password_hash = hash_password(password)

        # Mark OTP as used.
        matched_record.used_at = now

        # Invalidate all other unused OTPs for this merchant.
        other_requests = db.query(
            MerchantPasswordReset
        ).filter(
            MerchantPasswordReset.merchant_id == merchant.id,
            MerchantPasswordReset.used_at.is_(None),
            MerchantPasswordReset.id != matched_record.id,
        ).all()

        for request in other_requests:
            request.used_at = now

        # Revoke all active refresh sessions.
        db.query(
            MerchantRefreshSession
        ).filter(
            MerchantRefreshSession.merchant_id == merchant.id,
            MerchantRefreshSession.revoked_at.is_(None),
        ).update(
            {"revoked_at": now},
            synchronize_session=False,
        )

        db.commit()

    except Exception:

        db.rollback()

        logger.exception(
            "Unable to reset merchant password."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to reset merchant password.",
        )

    return {
        "success": True,
        "message": "Password has been reset successfully.",
    }


# --------------------------------------------------
# CHANGE PASSWORD
# --------------------------------------------------

def change_password(
    merchant_id: str,
    current_password: str,
    new_password: str,
    db: Session,
):

    merchant = db.query(Merchant).filter(
        Merchant.id == merchant_id
    ).first()

    if not merchant:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Merchant account not found.",
        )

    # Verify current password.
    if not verify_password(
        current_password,
        merchant.password_hash,
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    # Prevent reusing current password.
    if verify_password(
        new_password,
        merchant.password_hash,
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from current password.",
        )

    try:

        now = utc_now()

        merchant.password_hash = hash_password(
            new_password
        )

        # Revoke active refresh sessions.
        db.query(
            MerchantRefreshSession
        ).filter(
            MerchantRefreshSession.merchant_id == merchant.id,
            MerchantRefreshSession.revoked_at.is_(None),
        ).update(
            {"revoked_at": now},
            synchronize_session=False,
        )

        db.commit()

    except Exception:

        db.rollback()

        logger.exception(
            "Unable to change merchant password."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to change merchant password.",
        )

    return {
        "success": True,
        "message": "Password changed successfully. Please log in again.",
    }


# --------------------------------------------------
# REFRESH MERCHANT TOKEN
# --------------------------------------------------

def refresh_merchant_token(
    refresh_token: str,
    db: Session,
):

    # Verify JWT.
    try:

        payload = jwt.decode(
            refresh_token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

    except jwt.PyJWTError:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    # Verify token type.
    if payload.get("tokenType") != "refresh":

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    merchant_id = payload.get("merchantId")
    jti = payload.get("jti")

    if not merchant_id or not jti:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    # Find and lock active refresh session.
    session = db.query(
        MerchantRefreshSession
    ).filter(
        MerchantRefreshSession.merchant_id == merchant_id,
        MerchantRefreshSession.jti == jti,
        MerchantRefreshSession.revoked_at.is_(None),
    ).with_for_update().first()

    if (
        not session
        or session.expires_at <= utc_now()
        or not secrets.compare_digest(
            session.token_hash,
            hash_token(refresh_token),
        )
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid or has already been used.",
        )

    # Verify merchant account.
    merchant = db.query(Merchant).filter(
        Merchant.id == merchant_id,
        Merchant.account_status == "APPROVED",
    ).first()

    if not merchant:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Merchant account is not active.",
        )

    try:

        # Revoke old refresh token.
        session.revoked_at = utc_now()

        # Create replacement access and refresh tokens.
        # Both changes are committed in one transaction.
        access_token = create_access_token({
            "sub": str(merchant.id),
            "merchantId": str(merchant.id),
            "businessType": merchant.business_type,
            "merchantType": merchant.merchant_type,
            "userRole": merchant.user_role,
        })

        new_refresh_token = create_refresh_token(
            merchant,
            db,
            commit=False,
        )

        db.commit()

    except Exception:

        db.rollback()

        logger.exception(
            "Unable to refresh merchant session."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to refresh merchant session.",
        )

    return {
        "accessToken": access_token,
        "refreshToken": new_refresh_token,
    }
