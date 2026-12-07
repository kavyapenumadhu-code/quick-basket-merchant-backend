from datetime import date
from decimal import Decimal
from typing import Optional, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class GroceryOfferCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=60
    )

    discountType: Literal["percentage", "flat"]

    value: Decimal = Field(gt=0)

    appliesTo: Literal["store", "category", "product"]

    categoryId: Optional[str] = None

    productId: Optional[str] = None

    startsAt: date

    endsAt: date

    active: bool = True

    @model_validator(mode="after")
    def validate_offer(self):

        if not self.name.strip():
            raise ValueError("Offer name cannot be empty")

        if self.endsAt < self.startsAt:
            raise ValueError("endsAt must be >= startsAt")

        if self.discountType == "percentage" and self.value > 100:
            raise ValueError(
                "Percentage must be between 0.01 and 100"
            )

        if self.appliesTo == "category" and not self.categoryId:
            raise ValueError("categoryId is required")

        if self.appliesTo == "product" and not self.productId:
            raise ValueError("productId is required")

        if self.appliesTo != "category" and self.categoryId:
            raise ValueError(
                "categoryId is only for category offers"
            )

        if self.appliesTo != "product" and self.productId:
            raise ValueError(
                "productId is only for product offers"
            )

        return self


class GroceryOfferUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=60
    )

    discountType: Optional[
        Literal["percentage", "flat"]
    ] = None

    value: Optional[Decimal] = Field(
        default=None,
        gt=0
    )

    appliesTo: Optional[
        Literal["store", "category", "product"]
    ] = None

    categoryId: Optional[str] = None

    productId: Optional[str] = None

    startsAt: Optional[date] = None

    endsAt: Optional[date] = None

    active: Optional[bool] = None