
import uuid

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    JSON,
    String,
    Text,
    func,
)

from app.database.connection import Base


class Merchant(Base):

    __tablename__ = "merchants"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    owner_name = Column(String(100), nullable=False)

    business_name = Column(String(100), nullable=False)

    business_address = Column(String(250), nullable=False)

    document_ref = Column(String(64), nullable=True)

    merchant_type = Column(String(30), nullable=False)

    business_type = Column(
        String(20),
        nullable=False,
        index=True
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    phone = Column(
        String(15),
        unique=True,
        nullable=False
    )

    password_hash = Column(String(255), nullable=False)

    user_role = Column(
        String(30),
        default="MERCHANT_OWNER",
        nullable=False
    )

    account_status = Column(
        String(30),
        default="PENDING_VERIFICATION",
        nullable=False
    )

    permissions = Column(
        JSON,
        default=list,
        nullable=False
    )

    outlet_ids = Column(
        JSON,
        default=list,
        nullable=False
    )

    display_name = Column(String(100), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    photo_url = Column(Text, nullable=True)

    tagline = Column(String(120), nullable=True)

    delivery_estimate = Column(String(50), nullable=True)

    is_open = Column(Boolean, nullable=False, default=False)

    pause_reason = Column(String(140), nullable=True)
