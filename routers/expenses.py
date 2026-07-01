"""
Expenses Router — PostgreSQL version.
"""
from fastapi import APIRouter, Depends, HTTPException, status
import psycopg2.extras
from database import get_db_connection
from auth import get_current_user
from schemas import ExpenseCreate
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["expenses"])


@router.get("/expenses", response_model=list)
async def get_expenses(user_id: int = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cursor.execute("""
            SELECT e.id, e.user_id, e.category_id, e.amount, e.date, e.note,
                   e.created_at, c.name AS category_name, c.icon AS category_icon
            FROM expenses e
            LEFT JOIN categories c ON e.category_id = c.id
            WHERE e.user_id = %s
            ORDER BY e.date DESC, e.created_at DESC
        """, (user_id,))
        rows = [dict(r) for r in cursor.fetchall()]
        for r in rows:
            r["amount"]     = float(r["amount"])
            r["date"]       = str(r["date"])
            r["created_at"] = str(r["created_at"])
        return rows
    except Exception as e:
        logger.error(f"Error fetching expenses: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch expenses")
    finally:
        cursor.close()
        conn.close()


@router.post("/expenses", response_model=dict)
async def create_expense(expense: ExpenseCreate, user_id: int = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO expenses (user_id, category_id, amount, date, note)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
        """, (user_id, expense.category_id, expense.amount, expense.date, expense.note))
        new_id = cursor.fetchone()[0]
        conn.commit()
        return {"success": True, "id": new_id}
    except Exception as e:
        logger.error(f"Error creating expense: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to create expense")
    finally:
        cursor.close()
        conn.close()


@router.put("/expenses/{expense_id}", response_model=dict)
async def update_expense(expense_id: int, expense: ExpenseCreate, user_id: int = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE expenses
            SET category_id = %s, amount = %s, date = %s, note = %s
            WHERE id = %s AND user_id = %s
        """, (expense.category_id, expense.amount, expense.date, expense.note, expense_id, user_id))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Expense not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating expense: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to update expense")
    finally:
        cursor.close()
        conn.close()


@router.delete("/expenses/{expense_id}", response_model=dict)
async def delete_expense(expense_id: int, user_id: int = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM expenses WHERE id = %s AND user_id = %s", (expense_id, user_id)
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Expense not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting expense: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to delete expense")
    finally:
        cursor.close()
        conn.close()
