import uuid

from sqlalchemy import (
    Column,
    String,
    Boolean,
    Date,
    DateTime,
    Integer,
    Numeric,
    ForeignKey,
)
from sqlalchemy.sql import func

from app.database.connection import Base


class GroceryCoupon(Base):
    __tablename__ = "grocery_coupons"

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

    code = Column(String(20), nullable=False)

    discount_type = Column(String(20), nullable=False)

    value = Column(Numeric(10, 2), nullable=False)

    min_order_value = Column(
        Numeric(10, 2),
        default=0,
        nullable=False
    )

    usage_limit = Column(Integer, nullable=True)

    starts_at = Column(Date, nullable=False)

    ends_at = Column(Date, nullable=False)

    active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )