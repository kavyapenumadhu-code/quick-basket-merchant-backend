
import uuid

from sqlalchemy import Column, String, DateTime, ForeignKey, Index
from sqlalchemy.sql import func

from app.database.connection import Base


class MerchantPasswordReset(Base):
    __tablename__ = "merchant_password_resets"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    otp_hash = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class MerchantRefreshSession(Base):
    __tablename__ = "merchant_refresh_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    jti = Column(String(36), unique=True, nullable=False)
    token_hash = Column(String, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


Index(
    "idx_merchant_refresh_active",
    MerchantRefreshSession.merchant_id,
    MerchantRefreshSession.revoked_at,
)
