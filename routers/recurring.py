"""
Recurring Transactions Router
Recurring transaction management endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db_connection
from auth import get_current_user
from schemas import RecurringCreate, RecurringResponse
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["recurring"])

@router.get("/recurring", response_model=list)
async def get_recurring(user_id: int = Depends(get_current_user)):
    """Get all recurring transactions for the current user"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT r.*, c.name as category_name
            FROM recurring_transactions r
            LEFT JOIN categories c ON r.category_id = c.id
            WHERE r.user_id = %s
            ORDER BY r.start_date DESC
        """, (user_id,))
        return cursor.fetchall()
    except Exception as e:
        logger.error(f"Error fetching recurring transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch recurring transactions"
        )
    finally:
        cursor.close()
        conn.close()

@router.post("/recurring", response_model=dict)
async def create_recurring(rec: RecurringCreate, user_id: int = Depends(get_current_user)):
    """Create a new recurring transaction"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO recurring_transactions
            (user_id, type, category_id, amount, description, frequency, start_date, end_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (user_id, rec.type, rec.category_id, rec.amount, rec.description, 
              rec.frequency, rec.start_date, rec.end_date))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}
    except Exception as e:
        logger.error(f"Error creating recurring transaction: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create recurring transaction"
        )
    finally:
        cursor.close()
        conn.close()

@router.delete("/recurring/{rec_id}", response_model=dict)
async def delete_recurring(rec_id: int, user_id: int = Depends(get_current_user)):
    """Delete a recurring transaction"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM recurring_transactions WHERE id = %s AND user_id = %s",
            (rec_id, user_id)
        )
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recurring transaction not found"
            )
        
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting recurring transaction: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete recurring transaction"
        )
    finally:
        cursor.close()
        conn.close()
