
from typing import Any
import math

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    ConfigDict,
)


class DeliveryAreaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=-90, le=90)

    lng: float = Field(ge=-180, le=180)

    deliveryRadiusKm: float = Field(ge=0.5, le=25)

    serviceablePostalCodes: list[str] | None = None

    # Optional GeoJSON Polygon
    deliveryPolygon: dict[str, Any] | None = None

    @field_validator("serviceablePostalCodes")
    @classmethod
    def validate_postal_codes(cls, values):
        if values is None:
            return values

        for code in values:
            if not code.isdigit() or len(code) != 6:
                raise ValueError(
                    "Every serviceable postal code must contain 6 digits"
                )

        return values

    @field_validator("deliveryPolygon")
    @classmethod
    def validate_polygon(cls, value):

        # Polygon is optional
        if value is None:
            return None

        if not isinstance(value, dict):
            raise ValueError(
                "deliveryPolygon must be a GeoJSON object"
            )

        if value.get("type") != "Polygon":
            raise ValueError(
                "deliveryPolygon must be a GeoJSON Polygon"
            )

        coordinates = value.get("coordinates")

        if not isinstance(coordinates, list) or not coordinates:
            raise ValueError(
                "GeoJSON Polygon must contain coordinates"
            )

        for ring in coordinates:

            if not isinstance(ring, list) or len(ring) < 4:
                raise ValueError(
                    "Polygon rings must contain at least four positions"
                )

            for position in ring:

                if (
                    not isinstance(position, (list, tuple))
                    or len(position) != 2
                ):
                    raise ValueError(
                        "Each position must contain longitude and latitude only"
                    )

                longitude, latitude = position

                if (
                    isinstance(longitude, bool)
                    or isinstance(latitude, bool)
                    or not isinstance(longitude, (int, float))
                    or not isinstance(latitude, (int, float))
                    or not math.isfinite(longitude)
                    or not math.isfinite(latitude)
                    or not -180 <= longitude <= 180
                    or not -90 <= latitude <= 90
                ):
                    raise ValueError(
                        "Invalid GeoJSON longitude/latitude position"
                    )

            if ring[0] != ring[-1]:
                raise ValueError(
                    "Polygon rings must be closed"
                )

        return value


class StoreAvailabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    isOpen: bool

    pauseReason: str | None = Field(
        default=None,
        max_length=140,
    )
