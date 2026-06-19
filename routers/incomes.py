"""
Incomes Router
Income management endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db_connection
from auth import get_current_user
from schemas import IncomeCreate, IncomeResponse
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["incomes"])

@router.get("/incomes", response_model=list)
async def get_incomes(user_id: int = Depends(get_current_user)):
    """Get all incomes for the current user"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT i.*, c.name as category_name
            FROM incomes i
            LEFT JOIN categories c ON i.category_id = c.id
            WHERE i.user_id = %s
            ORDER BY i.date DESC
        """, (user_id,))
        return cursor.fetchall()
    except Exception as e:
        logger.error(f"Error fetching incomes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch incomes"
        )
    finally:
        cursor.close()
        conn.close()

@router.post("/incomes", response_model=dict)
async def create_income(income: IncomeCreate, user_id: int = Depends(get_current_user)):
    """Create a new income entry"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO incomes (user_id, category_id, amount, source, date, note)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (user_id, income.category_id, income.amount, income.source, income.date, income.note))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}
    except Exception as e:
        logger.error(f"Error creating income: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create income"
        )
    finally:
        cursor.close()
        conn.close()

@router.put("/incomes/{income_id}", response_model=dict)
async def update_income(income_id: int, income: IncomeCreate, user_id: int = Depends(get_current_user)):
    """Update an income entry"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE incomes
            SET category_id = %s, amount = %s, source = %s, date = %s, note = %s
            WHERE id = %s AND user_id = %s
        """, (income.category_id, income.amount, income.source, income.date, income.note, income_id, user_id))
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Income not found"
            )
        
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating income: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update income"
        )
    finally:
        cursor.close()
        conn.close()

@router.delete("/incomes/{income_id}", response_model=dict)
async def delete_income(income_id: int, user_id: int = Depends(get_current_user)):
    """Delete an income entry"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM incomes WHERE id = %s AND user_id = %s", (income_id, user_id))
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Income not found"
            )
        
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting income: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete income"
        )
    finally:
        cursor.close()
        conn.close()
