
from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel


# --------------------------------------------------
# MERCHANT SETTLEMENT RESPONSE
# --------------------------------------------------

class MerchantSettlementResponse(BaseModel):
    id: str
    periodStart: date
    periodEnd: date
    orderCount: int
    grossAmount: Decimal
    fees: Decimal
    refunds: Decimal
    netAmount: Decimal
    status: Literal["paid", "processing", "pending"]
    paidAt: Optional[datetime] = None
    reference: Optional[str] = None
