
from datetime import date
from decimal import Decimal
from typing import List

from pydantic import BaseModel


class DailyTrendItem(BaseModel):
    date: date
    orders: int
    value: Decimal


class MerchantDashboardResponse(BaseModel):
    totalRevenue: Decimal
    totalOrders: int
    averageOrderValue: Decimal
    needsActionCount: int
    outOfStockCount: int
    lowStockCount: int
    dailyTrend: List[DailyTrendItem]
