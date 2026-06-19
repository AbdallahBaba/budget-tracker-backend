"""
Transactions Router — combined income + expense timeline.
Serialises date/datetime fields to strings for JSON compatibility.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from database import get_connection
from auth import get_current_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Transactions"])


@router.get("/transactions")
def get_transactions(
    limit: int = Query(50, ge=1, le=200),
    user_id: int = Depends(get_current_user),
):
    """Return a combined, date-sorted list of income and expense records."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            (
                SELECT
                    i.id,
                    'income'       AS type,
                    i.amount,
                    i.date,
                    i.note,
                    i.source       AS description,
                    c.name         AS category_name,
                    c.icon         AS category_icon,
                    i.created_at
                FROM incomes i
                LEFT JOIN categories c ON i.category_id = c.id
                WHERE i.user_id = %s
            )
            UNION ALL
            (
                SELECT
                    e.id,
                    'expense'      AS type,
                    e.amount,
                    e.date,
                    e.note,
                    e.note         AS description,
                    c.name         AS category_name,
                    c.icon         AS category_icon,
                    e.created_at
                FROM expenses e
                LEFT JOIN categories c ON e.category_id = c.id
                WHERE e.user_id = %s
            )
            ORDER BY date DESC, created_at DESC
            LIMIT %s
        """, (user_id, user_id, limit))

        rows = cursor.fetchall()
        for r in rows:
            r["amount"]     = float(r["amount"])
            r["date"]       = str(r["date"])
            r["created_at"] = str(r["created_at"])

        total_income  = sum(r["amount"] for r in rows if r["type"] == "income")
        total_expense = sum(r["amount"] for r in rows if r["type"] == "expense")

        return {
            "success": True,
            "transactions": rows,
            "summary": {
                "income":  total_income,
                "expense": total_expense,
                "balance": total_income - total_expense,
            },
        }
    except Exception as e:
        logger.error(f"Error fetching transactions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch transactions.",
        )
    finally:
        cursor.close()
        conn.close()
