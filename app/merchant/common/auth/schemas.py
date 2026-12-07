
from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    model_validator
)


# -----------------------------------------
# MERCHANT REGISTRATION
# Shared by Grocery and Restaurant
# -----------------------------------------

class MerchantRegister(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True
    )

    merchantType: str = Field(..., min_length=1)

    businessType: str = Field(..., min_length=1)

    ownerName: str = Field(
        ...,
        min_length=1,
        max_length=100
    )

    businessName: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    storeName: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    businessAddress: str = Field(
        ...,
        min_length=5,
        max_length=250
    )

    documentRef: str | None = Field(
        default=None,
        max_length=64
    )

    email: EmailStr

    phone: str = Field(
        ...,
        min_length=10,
        max_length=15,
        pattern=r"^[6-9][0-9]{9}$"
    )

    password: str = Field(
        ...,
        min_length=8
    )

    @model_validator(mode="before")
    @classmethod
    def resolve_business_name(cls, values):

        if isinstance(values, dict):
            if not values.get("businessName") and values.get("storeName"):
                values["businessName"] = values["storeName"]

        return values


# -----------------------------------------
# MERCHANT LOGIN
# Shared by Grocery and Restaurant
# -----------------------------------------

class MerchantLogin(BaseModel):

    username: str = Field(
        ...,
        min_length=1
    )

    password: str = Field(
        ...,
        min_length=8
    )
