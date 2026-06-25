"""
Pydantic schemas for request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import date


# ── User schemas ──────────────────────────────────────────────────────────────
class UserRegister(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    username: str


# ── Expense schemas ───────────────────────────────────────────────────────────
class ExpenseCreate(BaseModel):
    category_id: Optional[int] = None
    amount: float = Field(..., gt=0)
    date: date
    note: Optional[str] = ""


class ExpenseResponse(ExpenseCreate):
    id: int
    user_id: int
    category_name: Optional[str] = None


# ── Category schemas ──────────────────────────────────────────────────────────
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    icon: Optional[str] = "💸"


class CategoryResponse(CategoryCreate):
    id: int
    user_id: Optional[int] = None


# ── Budget schemas ────────────────────────────────────────────────────────────
class BudgetCreate(BaseModel):
    category_id: int
    start_date: date
    end_date: date
    amount: float = Field(..., gt=0)
    alert_threshold: Optional[int] = Field(80, ge=1, le=100)


class BudgetResponse(BudgetCreate):
    id: int
    user_id: int
    spent: float = 0
    category_name: Optional[str] = None


# ── Alert threshold schema ────────────────────────────────────────────────────
class AlertThresholdUpdate(BaseModel):
    threshold: int = Field(..., ge=1, le=100)


# ── Recurring transaction schemas ─────────────────────────────────────────────
class RecurringCreate(BaseModel):
    category_id: Optional[int] = None
    amount: float = Field(..., gt=0)
    description: Optional[str] = ""
    frequency: str  # daily, weekly, monthly, yearly
    start_date: date
    end_date: Optional[date] = None


class RecurringResponse(RecurringCreate):
    id: int
    user_id: int
    last_generated: Optional[date] = None


# ── Dashboard schemas ─────────────────────────────────────────────────────────
class DashboardResponse(BaseModel):
    total_expense: float
    balance: float
    recent_transactions: list
    budget_status: Optional[dict] = None
