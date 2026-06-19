"""
Dashboard Router
Matches live DB: budgets.month is VARCHAR(7) 'YYYY-MM',
categories has no user_id column.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from database import get_db_connection
from auth import get_current_user
from datetime import date, timedelta
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
async def get_dashboard(user_id: int = Depends(get_current_user)):
    """Get dashboard summary for the current month."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        today = date.today()
        # YYYY-MM for budgets table
        month_key = today.strftime("%Y-%m")
        # YYYY-MM-DD range for incomes/expenses
        start = today.replace(day=1).isoformat()
        next_month = today.replace(day=28) + timedelta(days=4)
        end = (next_month.replace(day=1) - timedelta(days=1)).isoformat()

        # ── Total income ──
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total FROM incomes
            WHERE user_id = %s AND date BETWEEN %s AND %s
        """, (user_id, start, end))
        total_income = float(cursor.fetchone()["total"])

        # ── Total expense ──
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total FROM expenses
            WHERE user_id = %s AND date BETWEEN %s AND %s
        """, (user_id, start, end))
        total_expense = float(cursor.fetchone()["total"])

        # ── Recent 10 transactions ──
        cursor.execute("""
            (SELECT 'income' AS type, i.id, i.amount, i.date, i.note,
                    c.name AS category_name, c.icon AS category_icon
             FROM incomes i
             LEFT JOIN categories c ON i.category_id = c.id
             WHERE i.user_id = %s)
            UNION ALL
            (SELECT 'expense' AS type, e.id, e.amount, e.date, e.note,
                    c.name AS category_name, c.icon AS category_icon
             FROM expenses e
             LEFT JOIN categories c ON e.category_id = c.id
             WHERE e.user_id = %s)
            ORDER BY date DESC
            LIMIT 10
        """, (user_id, user_id))
        recent = cursor.fetchall()
        for r in recent:
            r["amount"] = float(r["amount"])
            r["date"] = str(r["date"])

        # ── Budget overview ──
        cursor.execute("""
            SELECT
                COUNT(b.id) AS total_budgets,
                COALESCE(SUM(b.amount), 0) AS total_budget_amount,
                COALESCE(SUM(
                    (SELECT COALESCE(SUM(e.amount), 0)
                     FROM expenses e
                     WHERE e.user_id = b.user_id
                       AND e.category_id = b.category_id
                       AND LEFT(e.date, 7) = b.month)
                ), 0) AS total_spent
            FROM budgets b
            WHERE b.user_id = %s AND b.month = %s
        """, (user_id, month_key))
        budget_info = cursor.fetchone()

        # ── Per-category budget details ──
        cursor.execute("""
            SELECT
                b.id,
                b.category_id,
                c.name  AS category_name,
                c.icon  AS category_icon,
                b.amount AS budget_amount,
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
            ORDER BY (spent / b.amount) DESC
        """, (user_id, month_key))
        budget_details_raw = cursor.fetchall()
        budget_details = [
            {**bd,
             "budget_amount": float(bd["budget_amount"]),
             "spent": float(bd["spent"])}
            for bd in budget_details_raw
        ]
        overspent = [bd for bd in budget_details if bd["spent"] > bd["budget_amount"]]

        # ── Expense breakdown by category ──
        cursor.execute("""
            SELECT
                c.name  AS category,
                c.icon  AS icon,
                SUM(e.amount) AS amount,
                COUNT(e.id)   AS count
            FROM expenses e
            LEFT JOIN categories c ON e.category_id = c.id
            WHERE e.user_id = %s AND e.date BETWEEN %s AND %s
            GROUP BY e.category_id, c.name, c.icon
            ORDER BY amount DESC
        """, (user_id, start, end))
        expense_breakdown = cursor.fetchall()
        for eb in expense_breakdown:
            eb["amount"] = float(eb["amount"])

        return {
            "period": {"start": start, "end": end},
            "summary": {
                "total_income":  total_income,
                "total_expense": total_expense,
                "balance":       total_income - total_expense,
            },
            "recent_transactions": recent,
            "budget_overview": {
                "total_budgets":        budget_info["total_budgets"],
                "total_budget_amount":  float(budget_info["total_budget_amount"] or 0),
                "total_spent":          float(budget_info["total_spent"] or 0),
            },
            "budget_details":       budget_details,
            "overspent_categories": overspent,
            "expense_breakdown":    expense_breakdown,
        }
    except Exception as e:
        logger.error(f"Error fetching dashboard: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch dashboard",
        )
    finally:
        cursor.close()
        conn.close()


@router.get("/reports/monthly")
async def get_monthly_report(
    month: str = Query(..., description="Month in YYYY-MM format"),
    user_id: int = Depends(get_current_user),
):
    """Get detailed monthly report."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        start = f"{month}-01"
        year, month_num = map(int, month.split("-"))
        if month_num == 12:
            next_m = date(year + 1, 1, 1)
        else:
            next_m = date(year, month_num + 1, 1)
        end = (next_m - timedelta(days=1)).isoformat()

        # ── Income by category ──
        cursor.execute("""
            SELECT c.name AS category, c.icon,
                   SUM(i.amount) AS amount, COUNT(i.id) AS count
            FROM incomes i
            LEFT JOIN categories c ON i.category_id = c.id
            WHERE i.user_id = %s AND i.date BETWEEN %s AND %s
            GROUP BY i.category_id, c.name, c.icon
            ORDER BY amount DESC
        """, (user_id, start, end))
        income_breakdown = cursor.fetchall()
        for r in income_breakdown:
            r["amount"] = float(r["amount"])

        # ── Expense by category ──
        cursor.execute("""
            SELECT c.name AS category, c.icon,
                   SUM(e.amount) AS amount, COUNT(e.id) AS count
            FROM expenses e
            LEFT JOIN categories c ON e.category_id = c.id
            WHERE e.user_id = %s AND e.date BETWEEN %s AND %s
            GROUP BY e.category_id, c.name, c.icon
            ORDER BY amount DESC
        """, (user_id, start, end))
        expense_breakdown = cursor.fetchall()
        for r in expense_breakdown:
            r["amount"] = float(r["amount"])

        # ── Daily summary ──
        cursor.execute("""
            SELECT
                DATE(date) AS day,
                SUM(CASE WHEN type = 'income'  THEN amount ELSE 0 END) AS daily_income,
                SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END) AS daily_expense
            FROM (
                SELECT date, 'income'  AS type, amount FROM incomes  WHERE user_id = %s
                UNION ALL
                SELECT date, 'expense' AS type, amount FROM expenses WHERE user_id = %s
            ) combined
            WHERE date BETWEEN %s AND %s
            GROUP BY DATE(date)
            ORDER BY day
        """, (user_id, user_id, start, end))
        daily_summary = cursor.fetchall()
        for r in daily_summary:
            r["day"] = str(r["day"])
            r["daily_income"]  = float(r["daily_income"])
            r["daily_expense"] = float(r["daily_expense"])

        # ── Totals ──
        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total FROM incomes
            WHERE user_id = %s AND date BETWEEN %s AND %s
        """, (user_id, start, end))
        total_income = float(cursor.fetchone()["total"])

        cursor.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total FROM expenses
            WHERE user_id = %s AND date BETWEEN %s AND %s
        """, (user_id, start, end))
        total_expense = float(cursor.fetchone()["total"])

        return {
            "month": month,
            "period": {"start": start, "end": end},
            "summary": {
                "total_income":  total_income,
                "total_expense": total_expense,
                "balance":       total_income - total_expense,
            },
            "income_breakdown":  income_breakdown,
            "expense_breakdown": expense_breakdown,
            "daily_summary":     daily_summary,
        }
    except Exception as e:
        logger.error(f"Error fetching monthly report: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch monthly report",
        )
    finally:
        cursor.close()
        conn.close()
