import re

from datetime import date
from decimal import Decimal
from typing import Optional, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class GroceryCouponCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        min_length=1,
        max_length=20
    )

    discountType: Literal["percentage", "flat"]

    value: Decimal = Field(gt=0)

    minOrderValue: Decimal = Field(ge=0)

    usageLimit: Optional[int] = Field(
        default=None,
        ge=1
    )

    startsAt: date

    endsAt: date

    active: bool = True

    @model_validator(mode="after")
    def validate_coupon(self):

        if not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", self.code):
            raise ValueError("Invalid coupon code")

        if self.endsAt < self.startsAt:
            raise ValueError("endsAt must be >= startsAt")

        if self.discountType == "percentage" and self.value > 100:
            raise ValueError(
                "Percentage must be between 0.01 and 100"
            )

        return self


class GroceryCouponUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=20
    )

    discountType: Optional[
        Literal["percentage", "flat"]
    ] = None

    value: Optional[Decimal] = Field(
        default=None,
        gt=0
    )

    minOrderValue: Optional[Decimal] = Field(
        default=None,
        ge=0
    )

    usageLimit: Optional[int] = Field(
        default=None,
        ge=1
    )

    startsAt: Optional[date] = None

    endsAt: Optional[date] = None

    active: Optional[bool] = None