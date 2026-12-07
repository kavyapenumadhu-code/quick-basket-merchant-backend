
from fastapi import Depends, HTTPException, status

from app.dependencies.auth import require_approved_merchant
from app.merchant.common.auth.models import Merchant


def require_restaurant_merchant(
    current_merchant: Merchant = Depends(require_approved_merchant)
):
    business_type = (current_merchant.business_type or "").upper()

    if business_type != "RESTAURANT":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Restaurant merchant account required."
        )

    return current_merchant
