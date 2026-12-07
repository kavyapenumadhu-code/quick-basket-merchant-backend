
import uuid

from sqlalchemy import (
    Column,
    String,
    Text,
    Date,
    DateTime,
    Numeric,
    ForeignKey,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.database.connection import Base


# --------------------------------------------------
# 1. MERCHANT REFUNDS
# --------------------------------------------------

class MerchantRefund(Base):
    __tablename__ = "merchant_refunds"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
    )

    order_id = Column(
        String(36),
        ForeignKey("merchant_orders.id", ondelete="CASCADE"),
        nullable=False,
    )

    customer = Column(String(150), nullable=False)
    item = Column(String(200), nullable=False)
    issue_type = Column(String(50), nullable=False)
    reason = Column(Text, nullable=False)

    amount = Column(Numeric(12, 2), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)

    status = Column(
        String(20),
        nullable=False,
        server_default="Requested",
    )

    claim_date = Column(
        Date,
        nullable=False,
        server_default=func.current_date(),
    )

    photos = Column(
        JSONB,
        server_default=text("'[]'::jsonb"),
    )

    merchant_decision = Column(String(20), nullable=True)
    resolution_type = Column(String(30), nullable=True)
    refund_amount = Column(Numeric(12, 2), nullable=True)
    merchant_note = Column(String(500), nullable=True)
    rejection_note = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


# --------------------------------------------------
# 2. REFUND HISTORY
# --------------------------------------------------

class MerchantRefundHistory(Base):
    __tablename__ = "merchant_refund_history"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    refund_id = Column(
        String(36),
        ForeignKey("merchant_refunds.id", ondelete="CASCADE"),
        nullable=False,
    )

    status = Column(String(30), nullable=False)

    event_date = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


# --------------------------------------------------
# 3. INTERNAL INVESTIGATION NOTES
# --------------------------------------------------

class MerchantRefundInternalNote(Base):
    __tablename__ = "merchant_refund_internal_notes"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    refund_id = Column(
        String(36),
        ForeignKey("merchant_refunds.id", ondelete="CASCADE"),
        nullable=False,
    )

    note = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


# --------------------------------------------------
# 4. REFUND IDEMPOTENCY
# --------------------------------------------------

class MerchantRefundIdempotency(Base):
    __tablename__ = "merchant_refund_idempotency"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
    )

    idempotency_key = Column(String(100), nullable=False)

    refund_id = Column(
        String(36),
        ForeignKey("merchant_refunds.id", ondelete="CASCADE"),
        nullable=False,
    )

    request_hash = Column(String(64), nullable=False)
    response_json = Column(JSONB, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "merchant_id",
            "idempotency_key",
            name="uq_merchant_refund_idempotency",
        ),
    )
