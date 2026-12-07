
from datetime import date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.merchant.grocery.dependencies import require_grocery_merchant
from app.merchant.common.auth.models import Merchant

from app.merchant.grocery.orders.models import (
    MerchantOrder,
    MerchantOrderItem,
)

from app.merchant.grocery.reports.schemas import (
    MerchantOrdersReportResponse,
    OrderReportSummary,
    DailyOrderReport,
    TopProductReport,
)


router = APIRouter(
    prefix="/merchant/reports",
    tags=["Grocery Reports"],
)


IST = ZoneInfo("Asia/Kolkata")
ZERO = Decimal("0.00")


# --------------------------------------------------
# HELPER: MONEY CONVERSION
# --------------------------------------------------

def money(value) -> Decimal:
    if value is None:
        return ZERO

    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


# --------------------------------------------------
# HELPER: QUANTITY CONVERSION
# --------------------------------------------------

def quantity_value(value) -> Decimal:
    if value is None:
        return Decimal("0")

    return Decimal(str(value))


# --------------------------------------------------
# GET MERCHANT ORDERS REPORT
# --------------------------------------------------

@router.get(
    "/orders",
    response_model=MerchantOrdersReportResponse,
)
def get_merchant_orders_report(
    startDate: date = Query(
        ...,
        description="Report start date YYYY-MM-DD",
    ),

    endDate: date = Query(
        ...,
        description="Report end date YYYY-MM-DD",
    ),

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    # 1. Validate date range
    if startDate > endDate:
        raise HTTPException(
            status_code=400,
            detail="startDate cannot be later than endDate.",
        )

    if (endDate - startDate).days > 90:
        raise HTTPException(
            status_code=400,
            detail="Reporting period cannot exceed 90 days.",
        )

    # 2. Convert date range to IST timestamps
    start_datetime = datetime.combine(
        startDate,
        time.min,
        tzinfo=IST,
    )

    end_datetime = datetime.combine(
        endDate + timedelta(days=1),
        time.min,
        tzinfo=IST,
    )

    # 3. Fetch orders belonging to authenticated merchant
    orders = db.query(MerchantOrder).filter(
        MerchantOrder.merchant_id == current_merchant.id,
        MerchantOrder.created_at >= start_datetime,
        MerchantOrder.created_at < end_datetime,
    ).all()

    # 4. Separate cancelled and non-cancelled orders
    cancelled_orders = [
        order for order in orders
        if (order.status or "").lower() == "cancelled"
    ]

    active_orders = [
        order for order in orders
        if (order.status or "").lower() != "cancelled"
    ]

    total_orders = len(orders)
    cancelled_count = len(cancelled_orders)
    active_order_count = len(active_orders)

    # 5. Calculate revenue from non-cancelled orders
    total_value = sum(
        (money(order.total) for order in active_orders),
        ZERO,
    )

    average_value = (
        money(total_value / active_order_count)
        if active_order_count > 0
        else ZERO
    )

    cancellation_rate = (
        (
            Decimal(cancelled_count)
            / Decimal(total_orders)
        ) * Decimal("100")
        if total_orders > 0
        else ZERO
    )

    cancellation_rate = cancellation_rate.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )

    # 6. Prepare daily report rows, including zero-order days
    daily_data = {}

    current_day = startDate

    while current_day <= endDate:
        daily_data[current_day] = {
            "orders": 0,
            "cancelled": 0,
            "value": ZERO,
        }

        current_day += timedelta(days=1)

    for order in orders:

        if order.created_at is None:
            continue

        order_date = order.created_at.astimezone(IST).date()

        if order_date not in daily_data:
            continue

        if (order.status or "").lower() == "cancelled":
            daily_data[order_date]["cancelled"] += 1

        else:
            daily_data[order_date]["orders"] += 1
            daily_data[order_date]["value"] += money(order.total)

    daily_rows = [
        DailyOrderReport(
            date=day,
            orders=values["orders"],
            cancelled=values["cancelled"],
            value=money(values["value"]),
        )
        for day, values in sorted(daily_data.items())
    ]

    # 7. Fetch order items for non-cancelled orders only
    active_order_ids = [
        order.id for order in active_orders
    ]

    product_totals = defaultdict(
        lambda: {
            "name": "",
            "quantity": Decimal("0"),
            "value": ZERO,
        }
    )

    if active_order_ids:

        order_items = db.query(MerchantOrderItem).filter(
            MerchantOrderItem.order_id.in_(active_order_ids)
        ).all()

        for item in order_items:

            product_id = item.product_id or item.name

            product_name = item.name or "Unknown Product"
            quantity = quantity_value(item.quantity)
            item_price = money(item.price)

            product_totals[product_id]["name"] = product_name
            product_totals[product_id]["quantity"] += quantity

            product_totals[product_id]["value"] += (
                quantity * item_price
            )

    # 8. Sort by revenue and return top 10 products
    sorted_products = sorted(
        product_totals.items(),
        key=lambda entry: entry[1]["value"],
        reverse=True,
    )[:10]

    top_products = [
        TopProductReport(
            id=str(product_id),
            name=details["name"],
            quantity=details["quantity"],
            value=money(details["value"]),
        )
        for product_id, details in sorted_products
    ]

    # 9. Build summary
    summary = OrderReportSummary(
        totalValue=money(total_value),
        totalOrders=total_orders,
        averageValue=average_value,
        cancelledCount=cancelled_count,
        cancellationRate=cancellation_rate,
    )

    # 10. Return complete report
    return MerchantOrdersReportResponse(
        summary=summary,
        dailyRows=daily_rows,
        topProducts=top_products,
    )
