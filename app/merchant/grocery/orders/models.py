
import uuid

from sqlalchemy import (
    Column,
    String,
    DateTime,
    Numeric,
    Integer,
    ForeignKey,
    JSON,
    UniqueConstraint
)
from sqlalchemy.sql import func

from app.database.connection import Base


class MerchantOrder(Base):
    __tablename__ = "merchant_orders"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    order_number = Column(String(40), nullable=False)

    status = Column(
        String(30),
        nullable=False,
        default="new"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    phone = Column(String(20))

    payment_status = Column(String(40))

    subtotal = Column(
        Numeric(12, 2),
        nullable=False,
        default=0
    )

    total = Column(
        Numeric(12, 2),
        nullable=False,
        default=0
    )

    delivery_address = Column(
        JSON,
        nullable=False
    )

    estimated_preparation_minutes = Column(Integer)

    cancellation_reason = Column(String(250))


class MerchantOrderItem(Base):
    __tablename__ = "merchant_order_items"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    order_id = Column(
        String(36),
        ForeignKey("merchant_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    product_id = Column(String(36))

    name = Column(String(200), nullable=False)

    quantity = Column(
        Numeric(10, 2),
        nullable=False
    )

    unit = Column(String(50), nullable=False)

    price = Column(
        Numeric(12, 2),
        nullable=False
    )

    availability = Column(
        String(20),
        nullable=False,
        default="available"
    )


class MerchantOrderIdempotency(Base):
    __tablename__ = "merchant_order_idempotency"

    __table_args__ = (
        UniqueConstraint(
            "merchant_id",
            "idempotency_key",
            name="uq_merchant_order_idempotency",
        ),
    )

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False
    )

    idempotency_key = Column(
        String(100),
        nullable=False
    )

    order_id = Column(
        String(36),
        ForeignKey("merchant_orders.id", ondelete="CASCADE"),
        nullable=False
    )

    request_hash = Column(
        String(64),
        nullable=False
    )

    response_json = Column(
        JSON,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )