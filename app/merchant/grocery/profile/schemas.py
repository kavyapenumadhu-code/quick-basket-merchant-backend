import re

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class MerchantProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    displayName: str | None = Field(
        default=None,
        min_length=1,
        max_length=60
    )

    phone: str | None = None

    photoUrl: str | None = None

    ownerName: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    storeName: str | None = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    tagline: str | None = Field(
        default=None,
        max_length=120
    )

    deliveryEstimate: str | None = Field(
        default=None,
        max_length=50
    )

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        if value is None or value == "":
            return value

        if not re.fullmatch(r"[0-9]{8,}", value):
            raise ValueError(
                "Phone must contain at least 8 numeric digits"
            )

        return value

    @field_validator("photoUrl")
    @classmethod
    def validate_photo_url(cls, value):
        if value is None or value == "":
            return value

        if value.startswith("https://"):
            return value

        if value.startswith("data:image/"):
            if not value.startswith((
                "data:image/jpeg;base64,",
                "data:image/png;base64,",
                "data:image/webp;base64,"
            )):
                raise ValueError(
                    "Only JPEG, PNG, and WebP images are allowed"
                )

            if len(value) > 2 * 1024 * 1024:
                raise ValueError(
                    "Profile image must not exceed 2 MB"
                )

            return value

        raise ValueError(
            "photoUrl must be an HTTPS URL or supported image DataURL"
        )