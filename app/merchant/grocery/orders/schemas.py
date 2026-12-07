
from typing import Optional, Literal

from pydantic import BaseModel, ConfigDict, Field


class OrderStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal[
        "accepted",
        "preparing",
        "ready_for_pickup",
        "cancelled"
    ]

    estimatedPreparationMinutes: Optional[int] = Field(
        default=None,
        ge=1
    )

    cancellationReason: Optional[str] = Field(
        default=None,
        max_length=250
    )


class OrderItemAvailabilityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    availability: Literal["unavailable"]
