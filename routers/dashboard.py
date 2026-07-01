"""
Dashboard Router — PostgreSQL version.
Uses CURRENT_DATE instead of MySQL's CURDATE().
Subdate replaced with interval arithmetic.
"""
from fastapi import APIRouter, Depends, HTTPException
import psycopg2.extras
from database import get_db_connection
from auth import get_current_user
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
async def get_dashboard(user_id: int = Depends(get_current_user)):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        # Total expense (all time)
        cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = %s",
            (user_id,)
        )
        total_expense = float(cursor.fetchone()["total"])

        # Recent 10 transactions
        cursor.execute("""
            SELECT e.id, e.amount, e.date, e.note,
                   c.name AS category_name, c.icon AS category_icon
            FROM expenses e
            LEFT JOIN categories c ON e.category_id = c.id
            WHERE e.user_id = %s
            ORDER BY e.date DESC, e.created_at DESC
            LIMIT 10
        """, (user_id,))
        recent = [dict(r) for r in cursor.fetchall()]
        for r in recent:
            r["amount"] = float(r["amount"])
            r["date"]   = str(r["date"])

        # Budget overview (active only)
        cursor.execute("""
            SELECT
                COUNT(b.id) AS total_budgets,
                COALESCE(SUM(b.amount), 0) AS total_budget_amount,
                COALESCE(SUM(
                    (SELECT COALESCE(SUM(e.amount), 0)
                     FROM expenses e
                     WHERE e.user_id = b.user_id
                       AND e.category_id = b.category_id
                       AND e.date BETWEEN b.start_date AND b.end_date)
                ), 0) AS total_spent
            FROM budgets b
            WHERE b.user_id = %s
              AND b.start_date <= CURRENT_DATE
              AND b.end_date   >= CURRENT_DATE
        """, (user_id,))
        budget_info = dict(cursor.fetchone())

        # Per-category budget details (active)
        cursor.execute("""
            SELECT b.id, b.category_id, b.start_date, b.end_date, b.alert_threshold,
                   c.name AS category_name, c.icon AS category_icon,
                   b.amount AS budget_amount,
                   COALESCE(
                       (SELECT SUM(e.amount) FROM expenses e
                        WHERE e.user_id = b.user_id
                          AND e.category_id = b.category_id
                          AND e.date BETWEEN b.start_date AND b.end_date),
                       0
                   ) AS spent
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE b.user_id = %s
              AND b.start_date <= CURRENT_DATE
              AND b.end_date   >= CURRENT_DATE
            ORDER BY (
                COALESCE(
                    (SELECT SUM(e.amount) FROM expenses e
                     WHERE e.user_id = b.user_id
                       AND e.category_id = b.category_id
                       AND e.date BETWEEN b.start_date AND b.end_date),
                    0
                ) / b.amount
            ) DESC
        """, (user_id,))
        budget_details = []
        for bd in cursor.fetchall():
            d = dict(bd)
            d["budget_amount"] = float(d["budget_amount"])
            d["spent"]         = float(d["spent"])
            d["start_date"]    = str(d["start_date"])
            d["end_date"]      = str(d["end_date"])
            budget_details.append(d)

        overspent = [bd for bd in budget_details if bd["spent"] > bd["budget_amount"]]

        # Expense breakdown by category
        cursor.execute("""
            SELECT c.name AS category, c.icon AS icon,
                   SUM(e.amount) AS amount, COUNT(e.id) AS count
            FROM expenses e
            LEFT JOIN categories c ON e.category_id = c.id
            WHERE e.user_id = %s
            GROUP BY e.category_id, c.name, c.icon
            ORDER BY amount DESC
        """, (user_id,))
        expense_breakdown = [dict(r) for r in cursor.fetchall()]
        for eb in expense_breakdown:
            eb["amount"] = float(eb["amount"])

        return {
            "summary": {"total_expense": total_expense},
            "recent_transactions": recent,
            "budget_overview": {
                "total_budgets":       budget_info["total_budgets"],
                "total_budget_amount": float(budget_info["total_budget_amount"] or 0),
                "total_spent":         float(budget_info["total_spent"] or 0),
            },
            "budget_details":       budget_details,
            "overspent_categories": overspent,
            "expense_breakdown":    expense_breakdown,
        }
    except Exception as e:
        logger.error(f"Error fetching dashboard: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch dashboard")
    finally:
        cursor.close()
        conn.close()


@router.get("/reports/budget")
async def get_budget_report(
    user_id: int = Depends(get_current_user),
    from_date: str = None,
    to_date: str = None,
    category_id: int = None,
):
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        conditions = ["b.user_id = %s"]
        params     = [user_id]
        if from_date:
            conditions.append("b.end_date >= %s"); params.append(from_date)
        if to_date:
            conditions.append("b.start_date <= %s"); params.append(to_date)
        if category_id:
            conditions.append("b.category_id = %s"); params.append(category_id)

        where = " AND ".join(conditions)
        cursor.execute(f"""
            SELECT b.id, b.start_date, b.end_date, b.amount AS budget_amount,
                   b.alert_threshold, c.name AS category_name, c.icon AS category_icon,
                   COALESCE(
                       (SELECT SUM(e.amount) FROM expenses e
                        WHERE e.user_id = b.user_id
                          AND e.category_id = b.category_id
                          AND e.date BETWEEN b.start_date AND b.end_date),
                       0
                   ) AS expenses
            FROM budgets b
            LEFT JOIN categories c ON b.category_id = c.id
            WHERE {where}
            ORDER BY b.start_date ASC, b.end_date ASC, c.name ASC
        """, params)

        report_lines = []
        for r in cursor.fetchall():
            budget_amount = float(r["budget_amount"])
            expenses      = float(r["expenses"])
            balance       = budget_amount - expenses
            pct_used      = round(expenses / budget_amount * 100, 1) if budget_amount > 0 else 0.0
            report_lines.append({
                "id":              r["id"],
                "period_start":    str(r["start_date"]),
                "period_end":      str(r["end_date"]),
                "category_name":   r["category_name"] or "Uncategorized",
                "category_icon":   r["category_icon"] or "💸",
                "budget_amount":   budget_amount,
                "expenses":        expenses,
                "balance":         balance,
                "pct_used":        pct_used,
                "alert_threshold": int(r.get("alert_threshold") or 80),
                "overspent":       expenses > budget_amount,
            })

        total_budget    = sum(r["budget_amount"] for r in report_lines)
        total_expenses  = sum(r["expenses"]      for r in report_lines)
        overspent_count = sum(1 for r in report_lines if r["overspent"])

        cursor.execute(
            "SELECT id, name, icon FROM categories WHERE user_id = %s ORDER BY name", (user_id,)
        )
        categories = [dict(r) for r in cursor.fetchall()]

        return {
            "report": report_lines,
            "summary": {
                "total_budget":    total_budget,
                "total_expenses":  total_expenses,
                "total_balance":   total_budget - total_expenses,
                "budget_count":    len(report_lines),
                "overspent_count": overspent_count,
            },
            "categories": categories,
        }
    except Exception as e:
        logger.error(f"Error fetching budget report: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch budget report")
    finally:
        cursor.close()
        conn.close()
