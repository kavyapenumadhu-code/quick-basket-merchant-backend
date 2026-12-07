
import uuid

from decimal import Decimal
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    UploadFile,
    File,
    Form,
)

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.merchant.grocery.dependencies import require_grocery_merchant

from app.merchant.common.auth.models import Merchant

from app.merchant.grocery.inventory.models import (
    GroceryCategory,
    GrocerySubcategory,
    GroceryProduct,
)

from app.merchant.grocery.inventory.schemas import (
    GroceryCategoryUpdate,
    GrocerySubcategoryCreate,
    GrocerySubcategoryUpdate,
    GroceryProductCreate,
    GroceryProductUpdate,
)

from app.realtime.events import publish_merchant_event


router = APIRouter(
    prefix="/merchant",
    tags=["Grocery Inventory"],
)


# --------------------------------------------------
# CATEGORY IMAGE UPLOAD CONFIGURATION
# --------------------------------------------------

CATEGORY_UPLOAD_DIR = Path("uploads/grocery/categories")
CATEGORY_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_CATEGORY_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB

ALLOWED_CATEGORY_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


# --------------------------------------------------
# SAFE REAL-TIME EVENT PUBLISHING
# --------------------------------------------------

async def publish_event_safely(
    merchant_id,
    event_name,
    resource_type,
    resource_id,
    data,
):
    """
    Publish a best-effort merchant event after
    the database transaction has been committed.
    """
    try:
        await publish_merchant_event(
            merchant_id=str(merchant_id),
            event_name=event_name,
            resource_type=resource_type,
            resource_id=str(resource_id),
            data=data,
        )

    except Exception as exc:
        # Do not fail a successful REST operation
        # if WebSocket event delivery fails.
        print(
            f"WebSocket event publishing failed "
            f"for {event_name}: {exc}"
        )


# ==================================================
# 1. GET COMPLETE GROCERY INVENTORY
# ==================================================

@router.get("/inventory")
def get_grocery_inventory(
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    # Fetch active categories belonging to this merchant.
    categories = (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.merchant_id == merchant_id,
            GroceryCategory.is_active == True,
        )
        .order_by(GroceryCategory.name)
        .all()
    )

    category_response = []

    for category in categories:

        # Fetch active subcategories under this category.
        subcategories = (
            db.query(GrocerySubcategory)
            .filter(
                GrocerySubcategory.merchant_id == merchant_id,
                GrocerySubcategory.category_id == category.id,
                GrocerySubcategory.is_active == True,
            )
            .order_by(GrocerySubcategory.name)
            .all()
        )

        category_response.append({
            "id": category.id,
            "name": category.name,
            "imageUrl": category.image_url,
            "imagePath": category.image_path,
            "subcategories": [
                {
                    "id": subcategory.id,
                    "name": subcategory.name,
                }
                for subcategory in subcategories
            ],
        })

    # Fetch active products belonging to this merchant.
    products = (
        db.query(GroceryProduct)
        .filter(
            GroceryProduct.merchant_id == merchant_id,
            GroceryProduct.is_active == True,
        )
        .order_by(GroceryProduct.name)
        .all()
    )

    product_response = []

    for product in products:

        category = (
            db.query(GroceryCategory)
            .filter(
                GroceryCategory.id == product.category_id,
                GroceryCategory.merchant_id == merchant_id,
            )
            .first()
        )

        subcategory = None

        if product.subcategory_id:
            subcategory = (
                db.query(GrocerySubcategory)
                .filter(
                    GrocerySubcategory.id == product.subcategory_id,
                    GrocerySubcategory.merchant_id == merchant_id,
                )
                .first()
            )

        product_response.append({
            "id": product.id,
            "name": product.name,
            "categoryId": product.category_id,
            "categoryName": category.name if category else None,
            "subcategoryId": product.subcategory_id,
            "subcategoryName": (
                subcategory.name if subcategory else None
            ),
            "sellingPrice": float(product.selling_price),
            "mrp": float(product.mrp),
            "price": float(product.price),
            "availableQuantity": product.available_quantity,
            "unit": product.unit,
            "imageUrl": product.image_url,
            "imageAlt": product.image_alt,
            "imageMode": product.image_mode,
            "imagePosition": product.image_position,
            "badge": product.badge,
            "description": product.description,
        })

    return {
        "store": {
            "name": current_merchant.business_name,
            "tagline": current_merchant.tagline,
            "deliveryEstimate": current_merchant.delivery_estimate,
        },
        "categories": category_response,
        "products": product_response,
    }


# ==================================================
# 2. CREATE GROCERY CATEGORY
# ==================================================

@router.post(
    "/inventory/categories",
    status_code=status.HTTP_201_CREATED,
)
def create_grocery_category(
    name: str = Form(...),
    image_url: str | None = Form(None),
    image: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    # Validate category name.
    name = name.strip()

    if not name:
        raise HTTPException(
            status_code=400,
            detail="Category name cannot be empty",
        )

    # Check duplicate category for this merchant.
    existing_category = (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.merchant_id == merchant_id,
            func.lower(GroceryCategory.name) == name.lower(),
        )
        .first()
    )

    if existing_category:
        raise HTTPException(
            status_code=409,
            detail="A category with this name already exists",
        )

    # Normalize external image URL.
    image_url = image_url.strip() if image_url else None

    if image_url == "":
        image_url = None

    saved_image_path = None
    saved_file_path = None

    try:
        # Save an uploaded image when the merchant chooses a file.
        if image is not None:

            if image.content_type not in ALLOWED_CATEGORY_IMAGE_TYPES:
                raise HTTPException(
                    status_code=400,
                    detail="Only JPG, PNG and WEBP images are allowed",
                )

            file_content = image.file.read(
                MAX_CATEGORY_IMAGE_SIZE + 1
            )

            if not file_content:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded image is empty",
                )

            if len(file_content) > MAX_CATEGORY_IMAGE_SIZE:
                raise HTTPException(
                    status_code=400,
                    detail="Image size must not exceed 5 MB",
                )

            extension = ALLOWED_CATEGORY_IMAGE_TYPES[
                image.content_type
            ]

            filename = f"{uuid.uuid4().hex}{extension}"

            saved_file_path = CATEGORY_UPLOAD_DIR / filename

            with saved_file_path.open("wb") as uploaded_file:
                uploaded_file.write(file_content)

            # Save a relative URL path.
            saved_image_path = (
                f"/media/grocery/categories/{filename}"
            )

        new_category = GroceryCategory(
            id=str(uuid.uuid4()),
            merchant_id=merchant_id,
            name=name,
            image_url=image_url,
            image_path=saved_image_path,
            is_active=True,
        )

        db.add(new_category)
        db.commit()
        db.refresh(new_category)

    except HTTPException:
        db.rollback()

        if saved_file_path and saved_file_path.exists():
            try:
                saved_file_path.unlink()
            except OSError:
                pass

        raise

    except Exception:
        db.rollback()

        if saved_file_path and saved_file_path.exists():
            try:
                saved_file_path.unlink()
            except OSError:
                pass

        raise HTTPException(
            status_code=500,
            detail="Unable to create grocery category",
        )

    finally:
        if image is not None:
            image.file.close()

    return {
        "id": new_category.id,
        "name": new_category.name,
        "imageUrl": new_category.image_url,
        "imagePath": new_category.image_path,
        "subcategories": [],
    }


# ==================================================
# 3. UPDATE GROCERY CATEGORY
# ==================================================

@router.patch("/inventory/categories/{id}")
def update_grocery_category(
    id: str,
    payload: GroceryCategoryUpdate,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    category = (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.id == id,
            GroceryCategory.merchant_id == merchant_id,
            GroceryCategory.is_active == True,
        )
        .first()
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found",
        )

    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update",
        )

    if "name" in update_data:

        duplicate = (
            db.query(GroceryCategory)
            .filter(
                GroceryCategory.merchant_id == merchant_id,
                func.lower(GroceryCategory.name)
                == update_data["name"].lower(),
                GroceryCategory.id != id,
            )
            .first()
        )

        if duplicate:
            raise HTTPException(
                status_code=409,
                detail="A category with this name already exists",
            )

        category.name = update_data["name"]

    if "imageUrl" in update_data:
        category.image_url = update_data["imageUrl"] or None

    db.commit()
    db.refresh(category)

    return {
        "id": category.id,
        "name": category.name,
        "imageUrl": category.image_url,
    }


# ==================================================
# 4. DELETE GROCERY CATEGORY
# ==================================================

@router.delete("/inventory/categories/{id}")
def delete_grocery_category(
    id: str,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    category = (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.id == id,
            GroceryCategory.merchant_id == merchant_id,
            GroceryCategory.is_active == True,
        )
        .first()
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Category not found",
        )

    # Reject deletion if active products belong to this category.
    active_products = (
        db.query(GroceryProduct)
        .filter(
            GroceryProduct.merchant_id == merchant_id,
            GroceryProduct.category_id == id,
            GroceryProduct.is_active == True,
        )
        .first()
    )

    if active_products:
        raise HTTPException(
            status_code=400,
            detail=(
                "Move or remove this category’s products "
                "before deleting it."
            ),
        )

    # Remove its subcategories and then the category.
    db.query(GrocerySubcategory).filter(
        GrocerySubcategory.merchant_id == merchant_id,
        GrocerySubcategory.category_id == id,
    ).delete(synchronize_session=False)

    db.delete(category)
    db.commit()

    return {
        "success": True,
        "message": "Category deleted successfully",
    }


# ==================================================
# 5. CREATE GROCERY SUBCATEGORY
# ==================================================

@router.post(
    "/inventory/categories/{categoryId}/subcategories",
    status_code=status.HTTP_201_CREATED,
)
def create_grocery_subcategory(
    categoryId: str,
    payload: GrocerySubcategoryCreate,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    # Verify parent category belongs to this merchant.
    category = (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.id == categoryId,
            GroceryCategory.merchant_id == merchant_id,
            GroceryCategory.is_active == True,
        )
        .first()
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Grocery category not found",
        )

    # Check duplicate subcategory within the same category.
    existing_subcategory = (
        db.query(GrocerySubcategory)
        .filter(
            GrocerySubcategory.category_id == categoryId,
            GrocerySubcategory.merchant_id == merchant_id,
            func.lower(GrocerySubcategory.name)
            == payload.name.lower(),
        )
        .first()
    )

    if existing_subcategory:
        raise HTTPException(
            status_code=409,
            detail="This subcategory already exists in this category",
        )

    new_subcategory = GrocerySubcategory(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        category_id=categoryId,
        name=payload.name,
        is_active=True,
    )

    db.add(new_subcategory)
    db.commit()
    db.refresh(new_subcategory)

    return {
        "id": new_subcategory.id,
        "name": new_subcategory.name,
    }


# ==================================================
# 6. UPDATE GROCERY SUBCATEGORY
# ==================================================

@router.patch("/inventory/subcategories/{id}")
def update_grocery_subcategory(
    id: str,
    payload: GrocerySubcategoryUpdate,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    subcategory = (
        db.query(GrocerySubcategory)
        .filter(
            GrocerySubcategory.id == id,
            GrocerySubcategory.merchant_id == merchant_id,
            GrocerySubcategory.is_active == True,
        )
        .first()
    )

    if not subcategory:
        raise HTTPException(
            status_code=404,
            detail="Subcategory not found",
        )

    # Check duplicate name within the same parent category.
    duplicate = (
        db.query(GrocerySubcategory)
        .filter(
            GrocerySubcategory.category_id == subcategory.category_id,
            GrocerySubcategory.merchant_id == merchant_id,
            func.lower(GrocerySubcategory.name) == payload.name.lower(),
            GrocerySubcategory.id != id,
        )
        .first()
    )

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="This subcategory name already exists in this category",
        )

    subcategory.name = payload.name

    db.commit()
    db.refresh(subcategory)

    return {
        "id": subcategory.id,
        "name": subcategory.name,
    }


# ==================================================
# 7. DELETE GROCERY SUBCATEGORY
# ==================================================

@router.delete("/inventory/subcategories/{id}")
def delete_grocery_subcategory(
    id: str,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    subcategory = (
        db.query(GrocerySubcategory)
        .filter(
            GrocerySubcategory.id == id,
            GrocerySubcategory.merchant_id == merchant_id,
            GrocerySubcategory.is_active == True,
        )
        .first()
    )

    if not subcategory:
        raise HTTPException(
            status_code=404,
            detail="Subcategory not found",
        )

    # Check whether active products reference this subcategory.
    linked_product = (
        db.query(GroceryProduct)
        .filter(
            GroceryProduct.merchant_id == merchant_id,
            GroceryProduct.subcategory_id == id,
            GroceryProduct.is_active == True,
        )
        .first()
    )

    if linked_product:
        raise HTTPException(
            status_code=400,
            detail=(
                "Move or remove this subcategory's products "
                "before deleting it."
            ),
        )

    db.delete(subcategory)
    db.commit()

    return {
        "success": True,
        "message": "Subcategory deleted successfully",
    }


# ==================================================
# 8. INVENTORY HELPER FUNCTIONS
# ==================================================

def get_owned_category(
    db,
    merchant_id,
    category_id,
):
    return (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.id == category_id,
            GroceryCategory.merchant_id == merchant_id,
            GroceryCategory.is_active == True,
        )
        .first()
    )


def get_owned_subcategory(
    db,
    merchant_id,
    category_id,
    subcategory_id,
):
    if subcategory_id is None:
        return None

    return (
        db.query(GrocerySubcategory)
        .filter(
            GrocerySubcategory.id == subcategory_id,
            GrocerySubcategory.category_id == category_id,
            GrocerySubcategory.merchant_id == merchant_id,
            GrocerySubcategory.is_active == True,
        )
        .first()
    )


def product_response(db, product):
    category = (
        db.query(GroceryCategory)
        .filter(
            GroceryCategory.id == product.category_id
        )
        .first()
    )

    subcategory = None

    if product.subcategory_id:
        subcategory = (
            db.query(GrocerySubcategory)
            .filter(
                GrocerySubcategory.id == product.subcategory_id
            )
            .first()
        )

    return {
        "id": product.id,
        "name": product.name,
        "categoryId": product.category_id,
        "categoryName": category.name if category else None,
        "subcategoryId": product.subcategory_id,
        "subcategoryName": (
            subcategory.name if subcategory else None
        ),
        "sellingPrice": float(product.selling_price),
        "mrp": float(product.mrp),
        "price": float(product.price),
        "availableQuantity": product.available_quantity,
        "unit": product.unit,
        "imageUrl": product.image_url,
        "imageAlt": product.image_alt,
        "imageMode": product.image_mode,
        "imagePosition": product.image_position,
        "badge": product.badge,
        "description": product.description,
    }


# ==================================================
# 9. CREATE GROCERY PRODUCT
# ==================================================

@router.post(
    "/inventory/products",
    status_code=status.HTTP_201_CREATED,
)
async def create_grocery_product(
    payload: GroceryProductCreate,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    category = get_owned_category(
        db,
        merchant_id,
        payload.categoryId,
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Grocery category not found",
        )

    if payload.subcategoryId:

        subcategory = get_owned_subcategory(
            db,
            merchant_id,
            payload.categoryId,
            payload.subcategoryId,
        )

        if not subcategory:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Subcategory does not belong "
                    "to the selected category"
                ),
            )

    product = GroceryProduct(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        category_id=payload.categoryId,
        subcategory_id=payload.subcategoryId,
        name=payload.name,
        selling_price=payload.sellingPrice,
        mrp=payload.mrp,
        price=payload.price,
        available_quantity=payload.availableQuantity,
        unit=payload.unit,
        image_url=payload.imageUrl,
        image_alt=payload.imageAlt,
        image_mode=payload.imageMode or "standard",
        image_position=payload.imagePosition,
        badge=payload.badge,
        description=payload.description,
        is_active=True,
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    response = product_response(db, product)

    # Product creation changes both catalog and initial inventory.
    await publish_event_safely(
        merchant_id=merchant_id,
        event_name="catalog.product.updated",
        resource_type="product",
        resource_id=product.id,
        data={
            "productId": str(product.id),
            "name": product.name,
            "changeType": "created",
        },
    )

    await publish_event_safely(
        merchant_id=merchant_id,
        event_name="inventory.product.updated",
        resource_type="product",
        resource_id=product.id,
        data={
            "productId": str(product.id),
            "availableQuantity": product.available_quantity,
            "changeType": "created",
        },
    )

    return response


# ==================================================
# 10. UPDATE GROCERY PRODUCT
# ==================================================

@router.patch("/inventory/products/{id}")
async def update_grocery_product(
    id: str,
    payload: GroceryProductUpdate,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    merchant_id = current_merchant.id

    product = (
        db.query(GroceryProduct)
        .filter(
            GroceryProduct.id == id,
            GroceryProduct.merchant_id == merchant_id,
            GroceryProduct.is_active == True,
        )
        .first()
    )

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found",
        )

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update",
        )

    previous_quantity = product.available_quantity

    new_category_id = updates.get(
        "categoryId",
        product.category_id,
    )

    new_subcategory_id = updates.get(
        "subcategoryId",
        product.subcategory_id,
    )

    category = get_owned_category(
        db,
        merchant_id,
        new_category_id,
    )

    if not category:
        raise HTTPException(
            status_code=404,
            detail="Grocery category not found",
        )

    if new_subcategory_id is not None:

        subcategory = get_owned_subcategory(
            db,
            merchant_id,
            new_category_id,
            new_subcategory_id,
        )

        if not subcategory:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Subcategory does not belong "
                    "to the selected category"
                ),
            )

    new_selling_price = Decimal(
        str(
            updates.get(
                "sellingPrice",
                product.selling_price,
            )
        )
    )

    new_mrp = Decimal(
        str(
            updates.get(
                "mrp",
                product.mrp,
            )
        )
    )

    if new_selling_price <= 0 or new_selling_price > new_mrp:
        raise HTTPException(
            status_code=422,
            detail=(
                "sellingPrice must be greater than 0 "
                "and less than or equal to mrp"
            ),
        )

    if "price" in updates:

        new_price = Decimal(str(updates["price"]))

        if new_price != new_selling_price:
            raise HTTPException(
                status_code=422,
                detail="price must equal sellingPrice",
            )

    else:
        # Keep the backward-compatible price alias in sync.
        new_price = new_selling_price

    field_mapping = {
        "name": "name",
        "categoryId": "category_id",
        "subcategoryId": "subcategory_id",
        "sellingPrice": "selling_price",
        "mrp": "mrp",
        "availableQuantity": "available_quantity",
        "unit": "unit",
        "imageUrl": "image_url",
        "badge": "badge",
        "description": "description",
    }

    for request_field, model_field in field_mapping.items():

        if request_field in updates:

            value = updates[request_field]

            if request_field == "imageUrl" and value == "":
                value = None

            setattr(
                product,
                model_field,
                value,
            )

    product.price = new_price

    db.commit()
    db.refresh(product)

    response = product_response(db, product)

    # Publish catalog update event.
    await publish_event_safely(
        merchant_id=merchant_id,
        event_name="catalog.product.updated",
        resource_type="product",
        resource_id=product.id,
        data={
            "productId": str(product.id),
            "name": product.name,
            "changeType": "updated",
        },
    )

    # Publish inventory event only when quantity changes.
    if (
        "availableQuantity" in updates
        and updates["availableQuantity"] != previous_quantity
    ):

        await publish_event_safely(
            merchant_id=merchant_id,
            event_name="inventory.product.updated",
            resource_type="product",
            resource_id=product.id,
            data={
                "productId": str(product.id),
                "previousQuantity": previous_quantity,
                "availableQuantity": product.available_quantity,
                "changeType": "quantity_updated",
            },
        )

    return response


# ==================================================
# 11. DELETE GROCERY PRODUCT
# ==================================================

@router.delete("/inventory/products/{id}")
async def delete_grocery_product(
    id: str,
    db: Session = Depends(get_db),
    current_merchant: Merchant = Depends(require_grocery_merchant),
):
    product = (
        db.query(GroceryProduct)
        .filter(
            GroceryProduct.id == id,
            GroceryProduct.merchant_id == current_merchant.id,
            GroceryProduct.is_active == True,
        )
        .first()
    )

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found",
        )

    # Capture fields before deleting the row.
    product_id = str(product.id)
    product_name = product.name
    previous_quantity = product.available_quantity

    db.delete(product)
    db.commit()

    await publish_event_safely(
        merchant_id=current_merchant.id,
        event_name="catalog.product.updated",
        resource_type="product",
        resource_id=product_id,
        data={
            "productId": product_id,
            "name": product_name,
            "changeType": "deleted",
        },
    )

    await publish_event_safely(
        merchant_id=current_merchant.id,
        event_name="inventory.product.updated",
        resource_type="product",
        resource_id=product_id,
        data={
            "productId": product_id,
            "previousQuantity": previous_quantity,
            "availableQuantity": 0,
            "changeType": "deleted",
        },
    )

    return {
        "success": True,
    }
