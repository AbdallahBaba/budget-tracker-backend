"""
Budget Tracker API — Main Entry Point
FastAPI application with all routers registered.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers.auth        import router as auth_router
from routers.transactions import router as transaction_router
from routers.budgets     import router as budget_router
from routers.categories  import router as category_router
from routers.expenses    import router as expense_router
from routers.incomes     import router as income_router
from routers.otp         import router as otp_router
from routers.recurring   import router as recurring_router
from routers.dashboard   import router as dashboard_router
from routers.admin       import router as admin_router

app = FastAPI(
    title="Budget Tracker API",
    description="Personal budget and expense tracking application API.",
    version="2.0.0",
)

# ─────────────────────────────────────────────
# CORS — allow all origins for development
# ─────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────
# ROUTERS
# ─────────────────────────────────────────────
API = "/api"

app.include_router(auth_router,        prefix=API)
app.include_router(transaction_router, prefix=API)
app.include_router(budget_router,      prefix=API)
app.include_router(category_router,    prefix=API)
app.include_router(expense_router,     prefix=API)
app.include_router(income_router,      prefix=API)
app.include_router(otp_router,         prefix=API)
app.include_router(recurring_router,   prefix=API)
app.include_router(dashboard_router,   prefix=API)
app.include_router(admin_router,       prefix=API)


# ─────────────────────────────────────────────
# ROOT
# ─────────────────────────────────────────────
@app.get("/")
def root():
    return {
        "message": "Budget Tracker API v2.0 - Running Successfully",
        "docs": "/docs",
    }
