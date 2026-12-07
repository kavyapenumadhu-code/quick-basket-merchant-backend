import uuid

from sqlalchemy import (
    Column,
    String,
    Boolean,
    Date,
    DateTime,
    Numeric,
    ForeignKey,
)
from sqlalchemy.sql import func

from app.database.connection import Base


class GroceryOffer(Base):
    __tablename__ = "grocery_offers"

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

    name = Column(String(60), nullable=False)

    discount_type = Column(String(20), nullable=False)

    value = Column(Numeric(10, 2), nullable=False)

    applies_to = Column(String(20), nullable=False)

    category_id = Column(
        String(36),
        ForeignKey("grocery_categories.id")
    )

    product_id = Column(
        String(36),
        ForeignKey("grocery_products.id")
    )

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