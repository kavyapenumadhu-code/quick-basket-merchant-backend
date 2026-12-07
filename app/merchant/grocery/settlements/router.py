
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database.connection import get_db
from app.merchant.grocery.dependencies import require_grocery_merchant
from app.merchant.common.auth.models import Merchant

from app.merchant.grocery.orders.models import MerchantOrder
from app.merchant.grocery.refunds.models import MerchantRefund

from app.merchant.grocery.settlements.schemas import (
    MerchantSettlementResponse,
)


router = APIRouter(
    prefix="/merchant/settlements",
    tags=["Grocery Settlements"],
)


ZERO = Decimal("0.00")


# --------------------------------------------------
# HELPER: MONEY CONVERSION
# --------------------------------------------------

def money(value) -> Decimal:
    """
    Convert database numeric values to two-decimal INR amounts.
    """

    if value is None:
        return ZERO

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


# --------------------------------------------------
# GET MERCHANT SETTLEMENTS
# --------------------------------------------------

@router.get(
    "",
    response_model=list[MerchantSettlementResponse],
)
def get_merchant_settlements(
    from_date: Optional[date] = Query(
        default=None,
        alias="from",
        description="Settlement period start date (YYYY-MM-DD)",
    ),

    to_date: Optional[date] = Query(
        default=None,
        alias="to",
        description="Settlement period end date (YYYY-MM-DD)",
    ),

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    # --------------------------------------------------
    # 1. VALIDATE DATE RANGE
    # --------------------------------------------------

    if from_date and to_date and from_date > to_date:
        raise HTTPException(
            status_code=400,
            detail="'from' date cannot be later than 'to' date.",
        )

    # --------------------------------------------------
    # 2. FETCH PAID, NON-CANCELLED MERCHANT ORDERS
    # --------------------------------------------------

    orders_query = db.query(MerchantOrder).filter(
        MerchantOrder.merchant_id == current_merchant.id,
        func.lower(MerchantOrder.payment_status) == "paid",
        func.lower(MerchantOrder.status) != "cancelled",
    )

    # --------------------------------------------------
    # 3. APPLY DATE FILTERS
    # --------------------------------------------------

    if from_date:

        start_datetime = datetime.combine(
            from_date,
            time.min,
        )

        orders_query = orders_query.filter(
            MerchantOrder.created_at >= start_datetime
        )

    if to_date:

        end_datetime = datetime.combine(
            to_date + timedelta(days=1),
            time.min,
        )

        orders_query = orders_query.filter(
            MerchantOrder.created_at < end_datetime
        )

    orders = orders_query.all()

    # No eligible orders means no settlement records.
    if not orders:
        return []

    # --------------------------------------------------
    # 4. COLLECT ELIGIBLE ORDER IDS
    # --------------------------------------------------

    order_ids = [
        order.id for order in orders
    ]

    # --------------------------------------------------
    # 5. CALCULATE GROSS ORDER AMOUNT
    # --------------------------------------------------

    # Order totals are treated as GST-inclusive amounts.
    # GST is NOT added again during settlement calculation.

    gross_amount = sum(
        (money(order.total) for order in orders),
        ZERO,
    )

    order_count = len(orders)

    # --------------------------------------------------
    # 6. FETCH COMPLETED AND APPROVED REFUNDS ONLY
    # --------------------------------------------------

    # IMPORTANT:
    # Requested refunds are not deducted.
    # Accepted refunds are not deducted.
    # Rejected refunds are not deducted.
    # Only Completed refunds with ACCEPTED merchant
    # decisions are deducted from merchant settlements.

    refund_records = db.query(MerchantRefund).filter(
        MerchantRefund.merchant_id == current_merchant.id,

        MerchantRefund.order_id.in_(order_ids),

        func.lower(MerchantRefund.status) == "completed",

        func.upper(MerchantRefund.merchant_decision) == "ACCEPTED",

        MerchantRefund.refund_amount.isnot(None),

    ).all()

    # --------------------------------------------------
    # 7. CALCULATE COMPLETED REFUND AMOUNT
    # --------------------------------------------------

    refund_amount = sum(
        (
            money(refund.refund_amount)
            for refund in refund_records
        ),
        ZERO,
    )

    # --------------------------------------------------
    # 8. PLATFORM FEES
    # --------------------------------------------------

    # Fees remain zero until a platform-fee source
    # or configuration is implemented.

    fees = ZERO

    # --------------------------------------------------
    # 9. CALCULATE NET SETTLEMENT
    # --------------------------------------------------

    net_amount = gross_amount - fees - refund_amount

    # --------------------------------------------------
    # 10. DETERMINE SETTLEMENT PERIOD
    # --------------------------------------------------

    order_dates = [
        order.created_at.date()
        for order in orders
        if order.created_at is not None
    ]

    if not order_dates:
        return []

    period_start = from_date or min(order_dates)
    period_end = to_date or max(order_dates)

    # --------------------------------------------------
    # 11. GENERATE SETTLEMENT REFERENCE
    # --------------------------------------------------

    # This is a calculated reference only.
    # It is not an actual bank payout reference.

    settlement_id = (
        f"SET-{period_start.strftime('%Y%m%d')}-"
        f"{period_end.strftime('%Y%m%d')}"
    )

    # --------------------------------------------------
    # 12. BUILD SETTLEMENT RESPONSE
    # --------------------------------------------------

    settlement = MerchantSettlementResponse(
        id=settlement_id,

        periodStart=period_start,
        periodEnd=period_end,

        orderCount=order_count,

        grossAmount=gross_amount,
        fees=fees,
        refunds=refund_amount,
        netAmount=net_amount,

        status="pending",

        paidAt=None,
        reference=None,
    )

    return [settlement]
