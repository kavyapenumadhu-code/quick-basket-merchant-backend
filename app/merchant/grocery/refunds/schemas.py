
from datetime import date as DateType, datetime
from decimal import Decimal
from typing import Optional, Literal

from pydantic import BaseModel, Field, ConfigDict


# --------------------------------------------------
# REFUND HISTORY RESPONSE
# --------------------------------------------------

class RefundHistoryResponse(BaseModel):
    status: str
    date: datetime


# --------------------------------------------------
# INTERNAL NOTES RESPONSE
# --------------------------------------------------

class RefundInternalNoteResponse(BaseModel):
    note: str
    date: datetime


# --------------------------------------------------
# REFUND LIST RESPONSE
# --------------------------------------------------

class MerchantRefundResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    orderId: str = Field(validation_alias="order_id")
    customer: str
    item: str
    issueType: str = Field(validation_alias="issue_type")
    reason: str
    amount: Decimal
    quantity: Decimal
    status: str
    date: DateType = Field(validation_alias="claim_date")

    photos: list[str] = Field(default_factory=list)

    merchantDecision: Optional[str] = Field(
        default=None,
        validation_alias="merchant_decision",
    )

    resolutionType: Optional[str] = Field(
        default=None,
        validation_alias="resolution_type",
    )

    refundAmount: Optional[Decimal] = Field(
        default=None,
        validation_alias="refund_amount",
    )

    merchantNote: Optional[str] = Field(
        default=None,
        validation_alias="merchant_note",
    )

    rejectionNote: Optional[str] = Field(
        default=None,
        validation_alias="rejection_note",
    )

    history: list[RefundHistoryResponse] = Field(default_factory=list)
    internalNotes: list[RefundInternalNoteResponse] = Field(default_factory=list)


# --------------------------------------------------
# RESOLVE REFUND REQUEST
# --------------------------------------------------

class RefundResolveRequest(BaseModel):
    resolutionType: Literal[
        "FULL_REFUND",
        "PARTIAL_REFUND",
        "REPLACEMENT",
    ]

    refundAmount: Optional[Decimal] = Field(
        default=None,
        gt=0,
    )

    merchantNote: Optional[str] = Field(
        default=None,
        max_length=500,
    )


# --------------------------------------------------
# REJECT REFUND REQUEST
# --------------------------------------------------

class RefundRejectRequest(BaseModel):
    rejectionNote: str = Field(
        min_length=15,
    )


# --------------------------------------------------
# ADD INTERNAL INVESTIGATION NOTE
# --------------------------------------------------

class RefundInternalNoteRequest(BaseModel):
    note: str = Field(
        min_length=1,
    )
