"""
Budgets Router
Budgets now use start_date and end_date (DATE columns) instead of month (VARCHAR).
Each budget can have its own alert_threshold percentage (default 80%).
Spent is computed dynamically from expenses whose date falls within [start_date, end_date].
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


# ── Request model ─────────────────────────────────────────────────────────────
class BudgetCreate(BaseModel):
    category_id: int
    start_date: date
    end_date: date
    amount: float = Field(..., gt=0)
    alert_threshold: Optional[int] = Field(80, ge=1, le=100)


class BudgetUpdate(BaseModel):
    amount: Optional[float] = Field(None, gt=0)
    alert_threshold: Optional[int] = Field(None, ge=1, le=100)
    start_date: Optional[date] = None
    end_date: Optional[date] = None


# ── Shared SQL for spent subquery ─────────────────────────────────────────────
def _spent_subquery():
    return """
    COALESCE(
        (SELECT SUM(e.amount)
         FROM expenses e
         WHERE e.user_id = b.user_id
           AND e.category_id = b.category_id
           AND e.date BETWEEN b.start_date AND b.end_date),
        0
    ) AS spent
    """


# ── GET all budgets ───────────────────────────────────────────────────────────
@router.get("/budgets")
def get_budgets(
    user_id: int = Depends(get_current_user),
):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(f"""
            SELECT
                b.id,
                b.user_id,
                b.category_id,
                b.start_date,
                b.end_date,
                b.amount,
                b.alert_threshold,
                c.name AS category_name,
                c.icon AS category_icon,
                {_spent_subquery()}
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.user_id = %s
            ORDER BY b.start_date DESC, b.id DESC
        """, (user_id,))

        budgets = cursor.fetchall()
        for b in budgets:
            b["amount"] = float(b["amount"])
            b["spent"]  = float(b["spent"])
            b["start_date"] = str(b["start_date"])
            b["end_date"]   = str(b["end_date"])
            b["alert_threshold"] = b.get("alert_threshold") or 80
        return budgets
    except Exception as e:
        logger.error(f"Error fetching budgets: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch budgets.")
    finally:
        cursor.close()
        conn.close()


# ── CREATE budget ─────────────────────────────────────────────────────────────
@router.post("/budgets")
def create_budget(body: BudgetCreate, user_id: int = Depends(get_current_user)):
    if body.end_date < body.start_date:
        raise HTTPException(
            status_code=400,
            detail="end_date must be on or after start_date.",
        )
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO budgets (user_id, category_id, start_date, end_date, amount, alert_threshold)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (user_id, body.category_id, body.start_date, body.end_date,
              body.amount, body.alert_threshold))
        conn.commit()
        return {"success": True, "id": cursor.lastrowid, "message": "Budget saved."}
    except Exception as e:
        logger.error(f"Error creating budget: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to save budget.")
    finally:
        cursor.close()
        conn.close()


# ── UPDATE budget ─────────────────────────────────────────────────────────────
@router.put("/budgets/{budget_id}")
def update_budget(
    budget_id: int,
    body: BudgetUpdate,
    user_id: int = Depends(get_current_user),
):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Verify ownership
        cursor.execute(
            "SELECT id FROM budgets WHERE id = %s AND user_id = %s",
            (budget_id, user_id),
        )
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Budget not found.")

        # Build update fields dynamically
        fields = []
        params = []
        if body.amount is not None:
            fields.append("amount = %s"); params.append(body.amount)
        if body.alert_threshold is not None:
            fields.append("alert_threshold = %s"); params.append(body.alert_threshold)
        if body.start_date is not None:
            fields.append("start_date = %s"); params.append(body.start_date)
        if body.end_date is not None:
            fields.append("end_date = %s"); params.append(body.end_date)

        if not fields:
            return {"success": True, "message": "Nothing to update."}

        params.extend([budget_id, user_id])
        cursor.execute(
            f"UPDATE budgets SET {', '.join(fields)} WHERE id = %s AND user_id = %s",
            params,
        )
        conn.commit()
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating budget: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to update budget.")
    finally:
        cursor.close()
        conn.close()


# ── DELETE budget ─────────────────────────────────────────────────────────────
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


# ── BUDGET STATUS — for notifications ─────────────────────────────────────────
@router.get("/budget-status")
def get_budget_status(user_id: int = Depends(get_current_user)):
    """
    Real-time budget status for all active budgets.
    Active = today falls within [start_date, end_date].
    Used by notification system after each expense.
    """
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        today = date.today().isoformat()
        cursor.execute(f"""
            SELECT
                b.id,
                b.category_id,
                b.amount,
                b.alert_threshold,
                b.start_date,
                b.end_date,
                c.name AS category_name,
                c.icon AS category_icon,
                {_spent_subquery()}
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.user_id = %s
              AND b.start_date <= %s
              AND b.end_date >= %s
            ORDER BY b.id
        """, (user_id, today, today))

        rows = cursor.fetchall()
        result = []
        for row in rows:
            amount    = float(row["amount"])
            spent     = float(row["spent"])
            threshold = int(row.get("alert_threshold") or 80)
            pct       = round(spent / amount * 100, 2) if amount > 0 else 0.0
            result.append({
                "id":            row["id"],
                "category_id":   row["category_id"],
                "category_name": row["category_name"],
                "category_icon": row["category_icon"],
                "amount":        amount,
                "spent":         spent,
                "percentage":    pct,
                "alert_threshold": threshold,
                "is_over":       spent > amount,
                "near_limit":    (not (spent > amount)) and pct >= threshold,
                "start_date":    str(row["start_date"]),
                "end_date":      str(row["end_date"]),
            })
        return result
    except Exception as e:
        logger.error(f"Error fetching budget status: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch budget status.")
    finally:
        cursor.close()
        conn.close()
