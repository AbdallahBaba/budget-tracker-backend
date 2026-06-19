"""
Budgets Router
month is stored as VARCHAR(7): 'YYYY-MM'  (e.g. '2026-06')
Spent is computed dynamically using LEFT(date,7) = month — no DATE_FORMAT escaping issues.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from database import get_connection
from auth import get_current_user
from pydantic import BaseModel, Field
from typing import Optional
from datetime import date
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Budgets"])

# ── Shared SQL snippet ────────────────────────────────────────────────────────
_SPENT_SUBQUERY = """
    COALESCE(
        (SELECT SUM(e.amount)
         FROM expenses e
         WHERE e.user_id = b.user_id
           AND e.category_id = b.category_id
           AND LEFT(e.date, 7) = b.month),
        0
    ) AS spent
"""

_SELECT_COLS = """
    b.id,
    b.user_id,
    b.category_id,
    b.month,
    b.amount,
    c.name  AS category_name,
    c.icon  AS category_icon,
"""


class BudgetCreate(BaseModel):
    category_id: int
    month: str = Field(..., description="Month as YYYY-MM (e.g. 2026-06)")
    amount: float = Field(..., gt=0)


# ─────────────────────────────────────────────
# GET BUDGETS
# ─────────────────────────────────────────────
@router.get("/budgets")
def get_budgets(
    month: Optional[str] = Query(None),
    user_id: int = Depends(get_current_user),
):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if month:
            cursor.execute(f"""
                SELECT {_SELECT_COLS} {_SPENT_SUBQUERY}
                FROM budgets b
                LEFT JOIN categories c ON b.category_id = c.id
                WHERE b.user_id = %s AND b.month = %s
                ORDER BY b.id DESC
            """, (user_id, month))
        else:
            cursor.execute(f"""
                SELECT {_SELECT_COLS} {_SPENT_SUBQUERY}
                FROM budgets b
                LEFT JOIN categories c ON b.category_id = c.id
                WHERE b.user_id = %s
                ORDER BY b.month DESC, b.id DESC
            """, (user_id,))

        budgets = cursor.fetchall()
        for b in budgets:
            b["amount"] = float(b["amount"])
            b["spent"]  = float(b["spent"])
        return budgets
    except Exception as e:
        logger.error(f"Error fetching budgets: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch budgets.")
    finally:
        cursor.close()
        conn.close()


# ─────────────────────────────────────────────
# CREATE / UPDATE BUDGET
# ─────────────────────────────────────────────
@router.post("/budgets")
def create_budget(body: BudgetCreate, user_id: int = Depends(get_current_user)):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO budgets (user_id, category_id, month, amount)
            VALUES (%s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE amount = VALUES(amount)
        """, (user_id, body.category_id, body.month, body.amount))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid, "message": "Budget saved."}
    except Exception as e:
        logger.error(f"Error creating budget: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to save budget.")
    finally:
        cursor.close()
        conn.close()


# ─────────────────────────────────────────────
# DELETE BUDGET
# ─────────────────────────────────────────────
@router.delete("/budgets/{budget_id}")
def delete_budget(budget_id: int, user_id: int = Depends(get_current_user)):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM budgets WHERE id = %s AND user_id = %s",
            (budget_id, user_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Budget not found.")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting budget: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to delete budget.")
    finally:
        cursor.close()
        conn.close()


# ─────────────────────────────────────────────
# BUDGET STATUS — current month (for notifications)
# ─────────────────────────────────────────────
@router.get("/budget-status")
def get_budget_status(user_id: int = Depends(get_current_user)):
    """Real-time budget status for current month. Used by notification system."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        month_key = date.today().strftime("%Y-%m")
        cursor.execute("""
            SELECT
                b.id,
                b.category_id,
                b.amount,
                c.name  AS category_name,
                c.icon  AS category_icon,
                COALESCE(
                    (SELECT SUM(e.amount)
                     FROM expenses e
                     WHERE e.user_id = b.user_id
                       AND e.category_id = b.category_id
                       AND LEFT(e.date, 7) = b.month),
                    0
                ) AS spent
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.user_id = %s AND b.month = %s
            ORDER BY b.id
        """, (user_id, month_key))

        rows = cursor.fetchall()
        result = []
        for row in rows:
            amount = float(row["amount"])
            spent  = float(row["spent"])
            pct    = round(spent / amount * 100, 2) if amount > 0 else 0.0
            result.append({
                "id":            row["id"],
                "category_id":   row["category_id"],
                "category_name": row["category_name"],
                "category_icon": row["category_icon"],
                "amount":        amount,
                "spent":         spent,
                "percentage":    pct,
                "is_over":       spent > amount,
            })
        return result
    except Exception as e:
        logger.error(f"Error fetching budget status: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch budget status.")
    finally:
        cursor.close()
        conn.close()
