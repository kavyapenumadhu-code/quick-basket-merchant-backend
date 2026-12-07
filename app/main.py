
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import APP_NAME


# --------------------------------------------------
# MERCHANT AUTHENTICATION
# --------------------------------------------------

from app.merchant.common.auth.router import (
    router as merchant_auth_router,
)

from app.merchant.common.password_management.router import (
    router as merchant_password_management_router,
)


# --------------------------------------------------
# GROCERY PROFILE
# --------------------------------------------------

from app.merchant.grocery.profile.router import (
    router as grocery_profile_router,
)


# --------------------------------------------------
# GROCERY INVENTORY
# --------------------------------------------------

from app.merchant.grocery.inventory.router import (
    router as grocery_inventory_router,
)


# --------------------------------------------------
# GROCERY OFFERS
# --------------------------------------------------

from app.merchant.grocery.offers.router import (
    router as grocery_offers_router,
)


# --------------------------------------------------
# GROCERY COUPONS
# --------------------------------------------------

from app.merchant.grocery.coupons.router import (
    router as grocery_coupons_router,
)


# --------------------------------------------------
# GROCERY ORDERS
# --------------------------------------------------

from app.merchant.grocery.orders.router import (
    router as grocery_orders_router,
)


# --------------------------------------------------
# GROCERY STORE
# --------------------------------------------------

from app.merchant.grocery.store.router import (
    router as grocery_store_router,
)


# --------------------------------------------------
# GROCERY DASHBOARD
# --------------------------------------------------

from app.merchant.grocery.dashboard.router import (
    router as grocery_dashboard_router,
)


# --------------------------------------------------
# GROCERY REFUNDS
# --------------------------------------------------

from app.merchant.grocery.refunds.router import (
    router as grocery_refunds_router,
)


# --------------------------------------------------
# GROCERY REPORTS
# --------------------------------------------------

from app.merchant.grocery.reports.router import (
    router as grocery_reports_router,
)


# --------------------------------------------------
# GROCERY SETTLEMENTS
# --------------------------------------------------

from app.merchant.grocery.settlements.router import (
    router as grocery_settlements_router,
)


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title=APP_NAME,
    description="QuickBasket Backend API",
    version="1.0.0",
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# API CONFIGURATION
# --------------------------------------------------

API_PREFIX = "/api/v1"

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/media",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="media",
)


# --------------------------------------------------
# MERCHANT AUTHENTICATION ROUTES
# --------------------------------------------------

app.include_router(
    merchant_auth_router,
    prefix=API_PREFIX,
)

app.include_router(
    merchant_password_management_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY PROFILE ROUTES
# --------------------------------------------------

app.include_router(
    grocery_profile_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY STORE ROUTES
# --------------------------------------------------

app.include_router(
    grocery_store_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY INVENTORY ROUTES
# --------------------------------------------------

app.include_router(
    grocery_inventory_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY OFFERS ROUTES
# --------------------------------------------------

app.include_router(
    grocery_offers_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY COUPONS ROUTES
# --------------------------------------------------

app.include_router(
    grocery_coupons_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY ORDERS ROUTES
# --------------------------------------------------

app.include_router(
    grocery_orders_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY REFUNDS ROUTES
# --------------------------------------------------

app.include_router(
    grocery_refunds_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY DASHBOARD ROUTES
# --------------------------------------------------

app.include_router(
    grocery_dashboard_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY REPORTS ROUTES
# --------------------------------------------------

app.include_router(
    grocery_reports_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# GROCERY SETTLEMENTS ROUTES
# --------------------------------------------------

app.include_router(
    grocery_settlements_router,
    prefix=API_PREFIX,
)


# --------------------------------------------------
# ROOT ENDPOINT
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Welcome to QuickBasket Backend",
        "application": APP_NAME,
        "status": "running",
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }
