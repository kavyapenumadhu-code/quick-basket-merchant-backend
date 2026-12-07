
from datetime import date
from decimal import Decimal
from typing import List

from pydantic import BaseModel


# --------------------------------------------------
# ORDER REPORT SUMMARY
# --------------------------------------------------

class OrderReportSummary(BaseModel):
    totalValue: Decimal
    totalOrders: int
    averageValue: Decimal
    cancelledCount: int
    cancellationRate: Decimal


# --------------------------------------------------
# DAILY ORDER REPORT
# --------------------------------------------------

class DailyOrderReport(BaseModel):
    date: date
    orders: int
    cancelled: int
    value: Decimal


# --------------------------------------------------
# TOP PRODUCT REPORT
# --------------------------------------------------

class TopProductReport(BaseModel):
    id: str
    name: str
    quantity: Decimal
    value: Decimal


# --------------------------------------------------
# COMPLETE MERCHANT ORDERS REPORT
# --------------------------------------------------

class MerchantOrdersReportResponse(BaseModel):
    summary: OrderReportSummary
    dailyRows: List[DailyOrderReport]
    topProducts: List[TopProductReport]
