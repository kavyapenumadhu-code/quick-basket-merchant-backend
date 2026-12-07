
import re
from decimal import Decimal
from typing import Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


# ==================================================
# CATEGORY SCHEMAS
# ==================================================

class GroceryCategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    imageUrl: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Category name cannot be empty")

        return value

    @field_validator("imageUrl")
    @classmethod
    def validate_image_url(cls, value):
        if value is None or value == "":
            return value

        value = value.strip()

        if not value.startswith("https://"):
            raise ValueError("imageUrl must be a valid HTTPS URL")

        return value


class GroceryCategoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    imageUrl: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Category name cannot be empty")

        return value

    @field_validator("imageUrl")
    @classmethod
    def validate_image_url(cls, value):
        if value is None or value == "":
            return value

        value = value.strip()

        if not value.startswith("https://"):
            raise ValueError("imageUrl must be a valid HTTPS URL")

        return value


# ==================================================
# SUBCATEGORY SCHEMAS
# ==================================================

class GrocerySubcategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Subcategory name cannot be empty")

        return value


class GrocerySubcategoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Subcategory name cannot be empty")

        return value


# ==================================================
# PRODUCT VALIDATION CONFIGURATION
# ==================================================

UNIT_PATTERN = re.compile(
    r"^\d+(?:\.\d+)?\s+(g|kg|ml|L|pc|pcs|pack)$",
    re.IGNORECASE,
)


# ==================================================
# CREATE GROCERY PRODUCT
# ==================================================

class GroceryProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)

    categoryId: str
    subcategoryId: Optional[str] = None

    # All product prices are GST-inclusive.
    # No additional GST is added to these amounts.
    sellingPrice: Decimal = Field(gt=0)
    mrp: Decimal = Field(gt=0)

    # Backward-compatible field.
    # Must always equal sellingPrice.
    price: Decimal = Field(gt=0)

    availableQuantity: int = Field(ge=0)
    unit: str

    imageUrl: Optional[str] = None
    imageAlt: Optional[str] = Field(default=None, max_length=100)
    imageMode: Optional[str] = "standard"
    imagePosition: Optional[str] = None

    badge: Optional[str] = Field(default=None, max_length=20)
    description: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Product name cannot be empty")

        return value

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value):
        value = value.strip()

        if not UNIT_PATTERN.fullmatch(value):
            raise ValueError(
                "Unit must look like '500 g', '1 kg', '250 ml', "
                "'1 L', '1 pc', '6 pcs' or '1 pack'"
            )

        return value

    @field_validator("imageUrl")
    @classmethod
    def validate_image_url(cls, value):
        if value is not None and value != "":
            value = value.strip()

            if not value.startswith("https://"):
                raise ValueError("imageUrl must be an HTTPS URL")

        return value

    @field_validator("imageMode")
    @classmethod
    def validate_image_mode(cls, value):
        if value not in (None, "standard", "catalog-sheet"):
            raise ValueError(
                "imageMode must be standard or catalog-sheet"
            )

        return value

    @model_validator(mode="after")
    def validate_prices(self):

        if self.sellingPrice > self.mrp:
            raise ValueError(
                "sellingPrice must be less than or equal to mrp"
            )

        if self.price != self.sellingPrice:
            raise ValueError(
                "price must equal sellingPrice"
            )

        return self


# ==================================================
# UPDATE GROCERY PRODUCT
# ==================================================

class GroceryProductUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    categoryId: Optional[str] = None
    subcategoryId: Optional[str] = None

    # All product prices are GST-inclusive.
    # No additional GST is added to these amounts.
    sellingPrice: Optional[Decimal] = Field(
        default=None,
        gt=0,
    )

    mrp: Optional[Decimal] = Field(
        default=None,
        gt=0,
    )

    # Backward-compatible field.
    # Must always equal sellingPrice when supplied.
    price: Optional[Decimal] = Field(
        default=None,
        gt=0,
    )

    availableQuantity: Optional[int] = Field(
        default=None,
        ge=0,
    )

    unit: Optional[str] = None

    imageUrl: Optional[str] = None
    badge: Optional[str] = Field(
        default=None,
        max_length=20,
    )

    description: Optional[str] = Field(
        default=None,
        max_length=500,
    )

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Product name cannot be empty")

        return value

    @field_validator("unit")
    @classmethod
    def validate_unit(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not UNIT_PATTERN.fullmatch(value):
            raise ValueError("Invalid product unit format")

        return value

    @field_validator("imageUrl")
    @classmethod
    def validate_image_url(cls, value):
        if value is not None and value != "":
            value = value.strip()

            if not value.startswith("https://"):
                raise ValueError("imageUrl must be an HTTPS URL")

        return value

    @model_validator(mode="after")
    def validate_prices(self):

        if (
            self.sellingPrice is not None
            and self.mrp is not None
            and self.sellingPrice > self.mrp
        ):
            raise ValueError(
                "sellingPrice must be less than or equal to mrp"
            )

        if (
            self.price is not None
            and self.sellingPrice is not None
            and self.price != self.sellingPrice
        ):
            raise ValueError(
                "price must equal sellingPrice"
            )

        return self
