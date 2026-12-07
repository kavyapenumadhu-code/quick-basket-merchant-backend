
import uuid

from sqlalchemy import (
    Column,
    String,
    Boolean,
    Integer,
    ForeignKey,
    DateTime,
    Numeric,
    Text,
)
from sqlalchemy.sql import func

from app.database.connection import Base


class GroceryCategory(Base):
    __tablename__ = "grocery_categories"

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

    name = Column(String(100), nullable=False)
    image_url = Column(Text, nullable=True)
    image_path = Column(Text, nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class GrocerySubcategory(Base):
    __tablename__ = "grocery_subcategories"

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

    category_id = Column(
        String(36),
        ForeignKey("grocery_categories.id", ondelete="CASCADE"),
        nullable=False,
    )

    name = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )



class GroceryProduct(Base):
    __tablename__ = "grocery_products"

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

    category_id = Column(
        String(36),
        ForeignKey("grocery_categories.id"),
        nullable=False,
    )

    subcategory_id = Column(
        String(36),
        ForeignKey("grocery_subcategories.id"),
        nullable=True,
    )

    name = Column(String(100), nullable=False)

    # All product prices are GST-inclusive.
    selling_price = Column(Numeric(10, 2), nullable=False)
    mrp = Column(Numeric(10, 2), nullable=False)

    # Legacy compatibility field. Keep synchronized with selling_price.
    price = Column(Numeric(10, 2), nullable=False)

    available_quantity = Column(Integer, default=0, nullable=False)
    unit = Column(String(30), nullable=False)

    image_url = Column(Text, nullable=True)
    image_alt = Column(String(100), nullable=True)
    image_mode = Column(String(20), default="standard")
    image_position = Column(String(50), nullable=True)

    badge = Column(String(20), nullable=True)
    description = Column(String(500), nullable=True)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
