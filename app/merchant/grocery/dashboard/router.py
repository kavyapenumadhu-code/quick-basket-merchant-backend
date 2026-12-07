
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db

from app.merchant.grocery.dependencies import (
    require_grocery_merchant,
)

from app.merchant.common.auth.models import Merchant

from app.merchant.grocery.orders.models import MerchantOrder

from app.merchant.grocery.inventory.models import GroceryProduct

from app.merchant.grocery.dashboard.schemas import (
    MerchantDashboardResponse,
    DailyTrendItem,
)


router = APIRouter(
    prefix="/merchant/dashboard",
    tags=["Grocery Dashboard"]
)


IST = ZoneInfo("Asia/Kolkata")
ZERO = Decimal("0.00")


def money(value) -> Decimal:
    if value is None:
        return ZERO

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


@router.get(
    "",
    response_model=MerchantDashboardResponse
)
def get_merchant_dashboard(
    rangeMode: str = Query(default="7days"),
    startDate: date | None = Query(default=None),
    endDate: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):

    # 1. Determine the requested reporting period

    today = datetime.now(IST).date()

    if rangeMode == "today":
        period_start = today
        period_end = today

    elif rangeMode == "7days":
        period_start = today - timedelta(days=6)
        period_end = today

    elif rangeMode == "30days":
        period_start = today - timedelta(days=29)
        period_end = today

    elif rangeMode == "custom":

        if not startDate or not endDate:
            raise HTTPException(
                status_code=400,
                detail="startDate and endDate are required when rangeMode is custom."
            )

        if startDate > endDate:
            raise HTTPException(
                status_code=400,
                detail="startDate cannot be later than endDate."
            )

        period_start = startDate
        period_end = endDate

    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid rangeMode. Use today, 7days, 30days, or custom."
        )

    # 2. Convert date boundaries to IST timestamps

    start_datetime = datetime.combine(
        period_start,
        time.min,
        tzinfo=IST
    )

    end_datetime = datetime.combine(
        period_end + timedelta(days=1),
        time.min,
        tzinfo=IST
    )

    # 3. Fetch this merchant's orders in the period

    orders = db.query(MerchantOrder).filter(
        MerchantOrder.merchant_id == current_merchant.id,
        MerchantOrder.created_at >= start_datetime,
        MerchantOrder.created_at < end_datetime,
    ).all()

    # 4. Exclude cancelled orders

    active_orders = [
        order for order in orders
        if (order.status or "").lower() != "cancelled"
    ]

    total_orders = len(active_orders)

    total_revenue = sum(
        (money(order.total) for order in active_orders),
        ZERO
    )

    average_order_value = (
        money(total_revenue / total_orders)
        if total_orders > 0
        else ZERO
    )

    # 5. Count orders needing merchant action

    action_statuses = {
        "new",
        "accepted",
        "preparing"
    }

    needs_action_count = sum(
        1 for order in active_orders
        if (order.status or "").lower() in action_statuses
    )

    # 6. Fetch this merchant's products

    products = db.query(GroceryProduct).filter(
        GroceryProduct.merchant_id == current_merchant.id
    ).all()

    out_of_stock_count = sum(
        1 for product in products
        if product.available_quantity is not None
        and product.available_quantity <= 0
    )

    low_stock_count = sum(
        1 for product in products
        if product.available_quantity is not None
        and 0 < product.available_quantity <= 5
    )

    # 7. Prepare daily trend, including days with zero orders

    daily_data = {}

    current_day = period_start

    while current_day <= period_end:
        daily_data[current_day] = {
            "orders": 0,
            "value": ZERO
        }

        current_day += timedelta(days=1)

    for order in active_orders:

        if order.created_at is None:
            continue

        order_date = order.created_at.astimezone(IST).date()

        if order_date in daily_data:
            daily_data[order_date]["orders"] += 1
            daily_data[order_date]["value"] += money(order.total)

    daily_trend = [
        DailyTrendItem(
            date=day,
            orders=values["orders"],
            value=money(values["value"])
        )
        for day, values in sorted(daily_data.items())
    ]

    # 8. Return dashboard response

    return MerchantDashboardResponse(
        totalRevenue=money(total_revenue),
        totalOrders=total_orders,
        averageOrderValue=average_order_value,
        needsActionCount=needs_action_count,
        outOfStockCount=out_of_stock_count,
        lowStockCount=low_stock_count,
        dailyTrend=daily_trend,
    )
