\
import uuid

from sqlalchemy import (
    Column,
    String,
    Float,
    DateTime,
    ForeignKey,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.sql import func

from geoalchemy2 import Geometry

from app.database.connection import Base


class MerchantDeliveryArea(Base):
    __tablename__ = "merchant_delivery_areas"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    merchant_id = Column(
        String(36),
        ForeignKey("merchants.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    # Merchant/store location
    lat = Column(Float, nullable=False)

    lng = Column(Float, nullable=False)

    # Retained temporarily for compatibility with existing code.
    # Polygon will be the actual delivery boundary.
    delivery_radius_km = Column(Float, nullable=False)

    # Optional postal-code restrictions
    serviceable_postal_codes = Column(
        JSONB,
        nullable=True,
    )

    # PostGIS delivery boundary
    # Coordinates must use SRID 4326:
    # X = longitude, Y = latitude.
    delivery_polygon = Column(
        Geometry(
            geometry_type="POLYGON",
            srid=4326,
            spatial_index=True,
        ),
        nullable=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
