"""
Pydantic schemas for request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import date

# User schemas
class UserRegister(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    phone: str = Field(..., min_length=7, max_length=20)
    password: str = Field(..., min_length=6)

class UserLogin(BaseModel):
    phone: str
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    phone: str

# Income schemas
class IncomeCreate(BaseModel):
    category_id: Optional[int] = None
    amount: float = Field(..., gt=0)
    source: Optional[str] = ""
    date: date
    note: Optional[str] = ""

class IncomeResponse(IncomeCreate):
    id: int
    user_id: int
    category_name: Optional[str] = None

# Expense schemas
class ExpenseCreate(BaseModel):
    category_id: Optional[int] = None
    amount: float = Field(..., gt=0)
    date: date
    note: Optional[str] = ""

class ExpenseResponse(ExpenseCreate):
    id: int
    user_id: int
    category_name: Optional[str] = None

# Category schemas
class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    type: str  # income or expense

class CategoryResponse(CategoryCreate):
    id: int
    user_id: Optional[int] = None

# Budget schemas
class BudgetCreate(BaseModel):
    category_id: Optional[int] = None
    month: str  # YYYY-MM-01
    amount: float = Field(..., gt=0)

class BudgetResponse(BudgetCreate):
    id: int
    user_id: int
    spent: float = 0
    category_name: Optional[str] = None

# Recurring transaction schemas
class RecurringCreate(BaseModel):
    type: str  # income/expense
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

# Dashboard schemas
class DashboardResponse(BaseModel):
    total_income: float
    total_expense: float
    balance: float
    recent_transactions: list
    budget_status: Optional[dict] = None
