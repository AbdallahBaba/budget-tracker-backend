"""
Expenses Router
Expense management endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db_connection
from auth import get_current_user
from schemas import ExpenseCreate, ExpenseResponse
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["expenses"])

@router.get("/expenses", response_model=list)
async def get_expenses(user_id: int = Depends(get_current_user)):
    """Get all expenses for the current user"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT e.*, c.name as category_name
            FROM expenses e
            LEFT JOIN categories c ON e.category_id = c.id
            WHERE e.user_id = %s
            ORDER BY e.date DESC
        """, (user_id,))
        return cursor.fetchall()
    except Exception as e:
        logger.error(f"Error fetching expenses: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch expenses"
        )
    finally:
        cursor.close()
        conn.close()

@router.post("/expenses", response_model=dict)
async def create_expense(expense: ExpenseCreate, user_id: int = Depends(get_current_user)):
    """Create a new expense entry"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO expenses (user_id, category_id, amount, date, note)
            VALUES (%s, %s, %s, %s, %s)
        """, (user_id, expense.category_id, expense.amount, expense.date, expense.note))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}
    except Exception as e:
        logger.error(f"Error creating expense: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create expense"
        )
    finally:
        cursor.close()
        conn.close()

@router.put("/expenses/{expense_id}", response_model=dict)
async def update_expense(expense_id: int, expense: ExpenseCreate, user_id: int = Depends(get_current_user)):
    """Update an expense entry"""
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
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Expense not found"
            )
        
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating expense: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update expense"
        )
    finally:
        cursor.close()
        conn.close()

@router.delete("/expenses/{expense_id}", response_model=dict)
async def delete_expense(expense_id: int, user_id: int = Depends(get_current_user)):
    """Delete an expense entry"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM expenses WHERE id = %s AND user_id = %s", (expense_id, user_id))
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Expense not found"
            )
        
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting expense: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete expense"
        )
    finally:
        cursor.close()
        conn.close()
