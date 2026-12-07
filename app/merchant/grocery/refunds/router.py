
import uuid
import hashlib
import json

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Header,
    status,
)

from fastapi.encoders import jsonable_encoder

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db

from app.merchant.grocery.dependencies import require_grocery_merchant

from app.merchant.common.auth.models import Merchant

from app.merchant.grocery.refunds.models import (
    MerchantRefund,
    MerchantRefundHistory,
    MerchantRefundInternalNote,
    MerchantRefundIdempotency,
)

from app.merchant.grocery.refunds.schemas import (
    MerchantRefundResponse,
    RefundResolveRequest,
    RefundRejectRequest,
    RefundInternalNoteRequest,
)


router = APIRouter(
    prefix="/merchant/refunds",
    tags=["Merchant Refunds"],
)


# --------------------------------------------------
# HELPER 1: BUILD REFUND RESPONSE
# --------------------------------------------------

def build_refund_response(db: Session, refund: MerchantRefund):

    # Fetch refund history
    history_records = (
        db.query(MerchantRefundHistory)
        .filter(
            MerchantRefundHistory.refund_id == refund.id
        )
        .order_by(
            MerchantRefundHistory.event_date.asc()
        )
        .all()
    )

    # Fetch internal investigation notes
    note_records = (
        db.query(MerchantRefundInternalNote)
        .filter(
            MerchantRefundInternalNote.refund_id == refund.id
        )
        .order_by(
            MerchantRefundInternalNote.created_at.asc()
        )
        .all()
    )

    return {
        "id": refund.id,
        "order_id": refund.order_id,
        "customer": refund.customer,
        "item": refund.item,
        "issue_type": refund.issue_type,
        "reason": refund.reason,
        "amount": refund.amount,
        "quantity": refund.quantity,
        "status": refund.status,
        "claim_date": refund.claim_date,
        "photos": refund.photos or [],

        "merchant_decision": refund.merchant_decision,
        "resolution_type": refund.resolution_type,
        "refund_amount": refund.refund_amount,
        "merchant_note": refund.merchant_note,
        "rejection_note": refund.rejection_note,

        "history": [
            {
                "status": record.status,
                "date": record.event_date,
            }
            for record in history_records
        ],

        "internalNotes": [
            {
                "note": record.note,
                "date": record.created_at,
            }
            for record in note_records
        ],
    }


# --------------------------------------------------
# HELPER 2: CHECK MERCHANT REFUND OWNERSHIP
# --------------------------------------------------

def get_merchant_refund(
    db: Session,
    refund_id: str,
    merchant_id: str,
):

    refund = (
        db.query(MerchantRefund)
        .filter(
            MerchantRefund.id == refund_id,
            MerchantRefund.merchant_id == merchant_id,
        )
        .first()
    )

    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund case not found",
        )

    return refund


# --------------------------------------------------
# HELPER 3: GENERATE REQUEST HASH
# --------------------------------------------------

def generate_request_hash(
    action: str,
    refund_id: str,
    request_data: dict,
) -> str:

    payload = {
        "action": action,
        "refund_id": refund_id,
        "request": request_data,
    }

    canonical_json = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_json.encode("utf-8")
    ).hexdigest()


# --------------------------------------------------
# HELPER 4: FIND EXISTING IDEMPOTENCY RECORD
# --------------------------------------------------

def get_idempotency_record(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
):

    return (
        db.query(MerchantRefundIdempotency)
        .filter(
            MerchantRefundIdempotency.merchant_id == merchant_id,
            MerchantRefundIdempotency.idempotency_key == idempotency_key,
        )
        .first()
    )


# --------------------------------------------------
# HELPER 5: CHECK EXISTING IDEMPOTENCY REQUEST
# --------------------------------------------------

def check_existing_idempotency(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
    request_hash: str,
):

    existing = get_idempotency_record(
        db,
        merchant_id,
        idempotency_key,
    )

    if existing:

        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Idempotency-Key was already used "
                    "with a different request."
                ),
            )

        return existing.response_json

    return None


# --------------------------------------------------
# HELPER 6: SAVE IDEMPOTENCY RECORD
# --------------------------------------------------

def save_refund_idempotency(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
    refund_id: str,
    request_hash: str,
    response_data: dict,
):

    record = MerchantRefundIdempotency(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        idempotency_key=idempotency_key,
        refund_id=refund_id,
        request_hash=request_hash,
        response_json=response_data,
    )

    db.add(record)


# --------------------------------------------------
# HELPER 7: HANDLE IDEMPOTENCY CONFLICT
# --------------------------------------------------

def handle_idempotency_integrity_error(
    db: Session,
    merchant_id: str,
    idempotency_key: str,
    request_hash: str,
):

    db.rollback()

    existing = get_idempotency_record(
        db,
        merchant_id,
        idempotency_key,
    )

    if existing:

        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Idempotency-Key was already used "
                    "with a different request."
                ),
            )

        return existing.response_json

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unable to process refund request.",
    )


# --------------------------------------------------
# 1. GET ALL REFUNDS
# --------------------------------------------------

@router.get(
    "",
    response_model=list[MerchantRefundResponse],
)
def get_refunds(

    status_filter: Optional[str] = Query(
        default=None,
        alias="status",
    ),

    issue_filter: Optional[str] = Query(
        default=None,
        alias="issueFilter",
    ),

    search: Optional[str] = None,

    from_date: Optional[date] = Query(
        default=None,
        alias="fromDate",
    ),

    to_date: Optional[date] = Query(
        default=None,
        alias="toDate",
    ),

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    query = db.query(MerchantRefund).filter(
        MerchantRefund.merchant_id == current_merchant.id
    )

    # Status filter
    if status_filter and status_filter != "All":

        allowed_statuses = [
            "Requested",
            "Accepted",
            "Rejected",
            "Completed",
        ]

        if status_filter not in allowed_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid refund status filter",
            )

        query = query.filter(
            MerchantRefund.status == status_filter
        )

    # Issue type filter
    if issue_filter and issue_filter != "All":

        allowed_issues = [
            "Missing Item",
            "Damaged Item",
            "Wrong Item",
            "Spoiled/Expired Item",
        ]

        if issue_filter not in allowed_issues:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid issue filter",
            )

        query = query.filter(
            MerchantRefund.issue_type == issue_filter
        )

    # Search by case ID, order ID or customer
    if search:

        search_value = f"%{search.strip()}%"

        query = query.filter(
            MerchantRefund.id.ilike(search_value)
            | MerchantRefund.order_id.ilike(search_value)
            | MerchantRefund.customer.ilike(search_value)
        )

    # From date filter
    if from_date:

        query = query.filter(
            MerchantRefund.claim_date >= from_date
        )

    # To date filter
    if to_date:

        query = query.filter(
            MerchantRefund.claim_date <= to_date
        )

    # Date validation
    if from_date and to_date and from_date > to_date:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="fromDate cannot be later than toDate",
        )

    refunds = (
        query
        .order_by(MerchantRefund.claim_date.desc())
        .all()
    )

    return [
        build_refund_response(db, refund)
        for refund in refunds
    ]


# --------------------------------------------------
# 2. GET REFUND DETAILS BY ID
# --------------------------------------------------

@router.get(
    "/{refund_id}",
    response_model=MerchantRefundResponse,
)
def get_refund_details(

    refund_id: str,

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    refund = get_merchant_refund(
        db,
        refund_id,
        current_merchant.id,
    )

    return build_refund_response(
        db,
        refund,
    )


# --------------------------------------------------
# 3. RESOLVE REFUND WITH IDEMPOTENCY
# --------------------------------------------------

@router.post(
    "/{refund_id}/resolve",
    response_model=MerchantRefundResponse,
)
def resolve_refund(

    refund_id: str,

    request: RefundResolveRequest,

    idempotency_key: uuid.UUID = Header(
        ...,
        alias="Idempotency-Key",
    ),

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    key = str(idempotency_key)

    # 1. Generate request hash
    request_hash = generate_request_hash(
        "resolve",
        refund_id,
        request.model_dump(mode="json"),
    )

    # 2. Check whether request was already processed
    previous_response = check_existing_idempotency(
        db,
        current_merchant.id,
        key,
        request_hash,
    )

    if previous_response is not None:
        return previous_response

    # 3. Lock refund record to prevent concurrent changes
    refund = (
        db.query(MerchantRefund)
        .filter(
            MerchantRefund.id == refund_id,
            MerchantRefund.merchant_id == current_merchant.id,
        )
        .with_for_update()
        .first()
    )

    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund case not found",
        )

    # 4. Recheck after acquiring lock
    previous_response = check_existing_idempotency(
        db,
        current_merchant.id,
        key,
        request_hash,
    )

    if previous_response is not None:
        return previous_response

    # 5. Only Requested cases can be resolved
    if refund.status != "Requested":

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only Requested refund cases can be resolved",
        )

    resolution_type = request.resolutionType

    # 6. Validate resolution type

    # PARTIAL REFUND
    if resolution_type == "PARTIAL_REFUND":

        if request.refundAmount is None:

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="refundAmount is required for PARTIAL_REFUND",
            )

        if request.refundAmount >= refund.amount:

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Partial refund amount must be less "
                    "than the original amount"
                ),
            )

        refund.refund_amount = request.refundAmount

    # FULL REFUND
    elif resolution_type == "FULL_REFUND":

        if request.refundAmount is not None:

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Do not provide refundAmount for FULL_REFUND",
            )

        refund.refund_amount = refund.amount

    # REPLACEMENT
    elif resolution_type == "REPLACEMENT":

        if request.refundAmount is not None:

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="refundAmount is not applicable for REPLACEMENT",
            )

        refund.refund_amount = None

    # 7. Update refund
    refund.status = "Accepted"
    refund.merchant_decision = "ACCEPTED"
    refund.resolution_type = resolution_type
    refund.merchant_note = request.merchantNote
    refund.rejection_note = None
    refund.updated_at = datetime.now(timezone.utc)

    # 8. Add refund history
    history = MerchantRefundHistory(
        id=str(uuid.uuid4()),
        refund_id=refund.id,
        status="Accepted",
    )

    db.add(history)

    try:

        # Flush pending changes
        db.flush()

        # 9. Build JSON-safe response
        response_data = jsonable_encoder(
            build_refund_response(db, refund)
        )

        # 10. Save idempotency record
        save_refund_idempotency(
            db=db,
            merchant_id=current_merchant.id,
            idempotency_key=key,
            refund_id=refund.id,
            request_hash=request_hash,
            response_data=response_data,
        )

        # 11. Commit all changes together
        db.commit()

        return response_data

    except IntegrityError:

        return handle_idempotency_integrity_error(
            db,
            current_merchant.id,
            key,
            request_hash,
        )

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to resolve refund",
        )


# --------------------------------------------------
# 4. REJECT REFUND WITH IDEMPOTENCY
# --------------------------------------------------

@router.post(
    "/{refund_id}/reject",
    response_model=MerchantRefundResponse,
)
def reject_refund(

    refund_id: str,

    request: RefundRejectRequest,

    idempotency_key: uuid.UUID = Header(
        ...,
        alias="Idempotency-Key",
    ),

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    key = str(idempotency_key)

    # 1. Generate request hash
    request_hash = generate_request_hash(
        "reject",
        refund_id,
        request.model_dump(mode="json"),
    )

    # 2. Check whether request was already processed
    previous_response = check_existing_idempotency(
        db,
        current_merchant.id,
        key,
        request_hash,
    )

    if previous_response is not None:
        return previous_response

    # 3. Lock refund record
    refund = (
        db.query(MerchantRefund)
        .filter(
            MerchantRefund.id == refund_id,
            MerchantRefund.merchant_id == current_merchant.id,
        )
        .with_for_update()
        .first()
    )

    if not refund:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Refund case not found",
        )

    # 4. Recheck after acquiring lock
    previous_response = check_existing_idempotency(
        db,
        current_merchant.id,
        key,
        request_hash,
    )

    if previous_response is not None:
        return previous_response

    # 5. Only Requested cases can be rejected
    if refund.status != "Requested":

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only Requested refund cases can be rejected",
        )

    # 6. Update refund
    refund.status = "Rejected"
    refund.merchant_decision = "REJECTED"
    refund.rejection_note = request.rejectionNote
    refund.resolution_type = None
    refund.refund_amount = None
    refund.merchant_note = None
    refund.updated_at = datetime.now(timezone.utc)

    # 7. Add refund history
    history = MerchantRefundHistory(
        id=str(uuid.uuid4()),
        refund_id=refund.id,
        status="Rejected",
    )

    db.add(history)

    try:

        # Flush pending changes
        db.flush()

        # 8. Build JSON-safe response
        response_data = jsonable_encoder(
            build_refund_response(db, refund)
        )

        # 9. Save idempotency record
        save_refund_idempotency(
            db=db,
            merchant_id=current_merchant.id,
            idempotency_key=key,
            refund_id=refund.id,
            request_hash=request_hash,
            response_data=response_data,
        )

        # 10. Commit all changes together
        db.commit()

        return response_data

    except IntegrityError:

        return handle_idempotency_integrity_error(
            db,
            current_merchant.id,
            key,
            request_hash,
        )

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to reject refund",
        )


# --------------------------------------------------
# 5. ADD INTERNAL INVESTIGATION NOTE
# --------------------------------------------------

@router.post(
    "/{refund_id}/notes",
    response_model=MerchantRefundResponse,
)
def add_refund_internal_note(

    refund_id: str,

    request: RefundInternalNoteRequest,

    db: Session = Depends(get_db),

    current_merchant: Merchant = Depends(
        require_grocery_merchant
    ),
):

    refund = get_merchant_refund(
        db,
        refund_id,
        current_merchant.id,
    )

    note_text = request.note.strip()

    if not note_text:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Internal note cannot be empty",
        )

    note = MerchantRefundInternalNote(
        id=str(uuid.uuid4()),
        refund_id=refund.id,
        note=note_text,
    )

    db.add(note)

    try:

        db.commit()
        db.refresh(refund)

    except Exception:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to add internal note",
        )

    return build_refund_response(
        db,
        refund,
    )
