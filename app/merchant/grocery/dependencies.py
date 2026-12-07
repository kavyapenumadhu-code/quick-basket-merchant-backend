
from fastapi import Depends, HTTPException, status

from app.dependencies.auth import require_approved_merchant
from app.merchant.common.auth.models import Merchant


def require_grocery_merchant(
    current_merchant: Merchant = Depends(require_approved_merchant)
):
    merchant_type = (current_merchant.merchant_type or "").upper()
    business_type = (current_merchant.business_type or "").upper()

    if business_type != "GROCERY":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only grocery merchants can access these APIs."
        )

    if merchant_type not in ["RETAIL_STORE", "DARK_STORE"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Retail Stores and Dark Stores are allowed."
        )

    return current_merchant
