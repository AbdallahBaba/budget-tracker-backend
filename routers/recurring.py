"""
Recurring Transactions Router — expense-only (income removed).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db_connection
from auth import get_current_user
from pydantic import BaseModel, Field
from typing import Optional
from datetime import date
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["recurring"])


class RecurringCreate(BaseModel):
    category_id: Optional[int] = None
    amount: float = Field(..., gt=0)
    description: Optional[str] = ""
    frequency: str  # daily, weekly, monthly, yearly
    start_date: date
    end_date: Optional[date] = None


@router.get("/recurring", response_model=list)
async def get_recurring(user_id: int = Depends(get_current_user)):
    """Get all recurring expense transactions for the current user."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT r.*, c.name AS category_name
            FROM recurring_transactions r
            LEFT JOIN categories c ON r.category_id = c.id
            WHERE r.user_id = %s
            ORDER BY r.start_date DESC
        """, (user_id,))
        rows = cursor.fetchall()
        for r in rows:
            r["start_date"]     = str(r["start_date"]) if r.get("start_date") else None
            r["end_date"]       = str(r["end_date"])   if r.get("end_date")   else None
            r["last_generated"] = str(r["last_generated"]) if r.get("last_generated") else None
        return rows
    except Exception as e:
        logger.error(f"Error fetching recurring transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch recurring transactions",
        )
    finally:
        cursor.close()
        conn.close()


@router.post("/recurring", response_model=dict)
async def create_recurring(rec: RecurringCreate, user_id: int = Depends(get_current_user)):
    """Create a new recurring expense transaction."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO recurring_transactions
            (user_id, type, category_id, amount, description, frequency, start_date, end_date)
            VALUES (%s, 'expense', %s, %s, %s, %s, %s, %s)
        """, (user_id, rec.category_id, rec.amount, rec.description,
              rec.frequency, rec.start_date, rec.end_date))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}
    except Exception as e:
        logger.error(f"Error creating recurring transaction: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create recurring transaction",
        )
    finally:
        cursor.close()
        conn.close()


@router.delete("/recurring/{rec_id}", response_model=dict)
async def delete_recurring(rec_id: int, user_id: int = Depends(get_current_user)):
    """Delete a recurring transaction."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM recurring_transactions WHERE id = %s AND user_id = %s",
            (rec_id, user_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Recurring transaction not found.")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting recurring transaction: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete recurring transaction",
        )
    finally:
        cursor.close()
        conn.close()
