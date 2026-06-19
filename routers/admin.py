"""
Admin Router — restricted to authorised admin phone numbers only.
Authorised admins: Babs (0557817461) and Halima (0551222845).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db_connection
from auth import get_current_user
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Admin"])

# ── Authorised admin phone numbers ────────────────────────────────────────────
ADMIN_PHONES = {"0557817461", "0551222845"}


def _require_admin(user_id: int = Depends(get_current_user)) -> int:
    """Allow access only if the logged-in user's phone is in ADMIN_PHONES."""
    conn = get_db_connection()
    cur  = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT phone FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
        if not row or row["phone"] not in ADMIN_PHONES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access restricted. Contact system administrator.",
            )
        return user_id
    finally:
        cur.close()
        conn.close()


@router.get("/admin/overview")
def admin_overview(admin_id: int = Depends(_require_admin)):
    """High-level platform statistics."""
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT COUNT(*) AS total FROM users")
        total_users = cur.fetchone()["total"]

        cur.execute("""
            SELECT COUNT(*) AS cnt FROM users
            WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
        """)
        new_users_30d = cur.fetchone()["cnt"]

        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(amount),0) AS total FROM incomes")
        inc = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(amount),0) AS total FROM expenses")
        exp = cur.fetchone()
        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(amount),0) AS total FROM budgets")
        bud = cur.fetchone()

        cur.execute("""
            SELECT c.name AS category, SUM(e.amount) AS total, COUNT(e.id) AS count
            FROM expenses e JOIN categories c ON e.category_id = c.id
            GROUP BY c.id, c.name ORDER BY total DESC LIMIT 5
        """)
        top_cats = cur.fetchall()
        for r in top_cats:
            r["total"] = float(r["total"])

        cur.execute("""
            SELECT LEFT(date, 7) AS month,
                   SUM(CASE WHEN src='income'  THEN amount ELSE 0 END) AS income,
                   SUM(CASE WHEN src='expense' THEN amount ELSE 0 END) AS expense
            FROM (
                SELECT date, amount, 'income'  AS src FROM incomes
                UNION ALL
                SELECT date, amount, 'expense' AS src FROM expenses
            ) t
            WHERE date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
            GROUP BY LEFT(date, 7)
            ORDER BY month
        """)
        monthly_trend = cur.fetchall()
        for r in monthly_trend:
            r["income"]  = float(r["income"])
            r["expense"] = float(r["expense"])

        cur.execute("""
            SELECT id, name, phone, created_at
            FROM users ORDER BY created_at DESC LIMIT 5
        """)
        recent_users = cur.fetchall()
        for r in recent_users:
            r["created_at"] = str(r["created_at"])

        cur.execute("""
            SELECT u.id, u.name, u.phone,
                   (SELECT COUNT(*) FROM incomes  WHERE user_id=u.id) AS income_count,
                   (SELECT COUNT(*) FROM expenses WHERE user_id=u.id) AS expense_count,
                   (SELECT COALESCE(SUM(amount),0) FROM incomes  WHERE user_id=u.id) AS total_income,
                   (SELECT COALESCE(SUM(amount),0) FROM expenses WHERE user_id=u.id) AS total_expense
            FROM users u ORDER BY u.id
        """)
        user_stats = cur.fetchall()
        for r in user_stats:
            r["total_income"]  = float(r["total_income"])
            r["total_expense"] = float(r["total_expense"])

        return {
            "users":        {"total": total_users, "new_30d": new_users_30d},
            "transactions": {
                "income_count":  inc["cnt"],  "income_total":  float(inc["total"]),
                "expense_count": exp["cnt"], "expense_total": float(exp["total"]),
            },
            "budgets":                   {"count": bud["cnt"], "total": float(bud["total"])},
            "top_expense_categories":    top_cats,
            "monthly_trend":             monthly_trend,
            "recent_users":              recent_users,
            "user_stats":                user_stats,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Admin overview error: {e}")
        raise HTTPException(status_code=500, detail="Failed to load admin overview.")
    finally:
        cur.close()
        conn.close()


@router.get("/admin/users")
def admin_list_users(admin_id: int = Depends(_require_admin)):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute("""
            SELECT u.id, u.name, u.phone, u.created_at,
                   (SELECT COUNT(*) FROM incomes  WHERE user_id=u.id) AS incomes,
                   (SELECT COUNT(*) FROM expenses WHERE user_id=u.id) AS expenses,
                   (SELECT COUNT(*) FROM budgets  WHERE user_id=u.id) AS budgets,
                   (SELECT COALESCE(SUM(amount),0) FROM incomes  WHERE user_id=u.id) AS total_income,
                   (SELECT COALESCE(SUM(amount),0) FROM expenses WHERE user_id=u.id) AS total_expense
            FROM users u ORDER BY u.created_at DESC
        """)
        users = cur.fetchall()
        for u in users:
            u["created_at"]    = str(u["created_at"])
            u["total_income"]  = float(u["total_income"])
            u["total_expense"] = float(u["total_expense"])
        return users
    finally:
        cur.close()
        conn.close()


@router.delete("/admin/users/{uid}")
def admin_delete_user(uid: int, admin_id: int = Depends(_require_admin)):
    """Delete a user. Admins cannot delete other admins or themselves."""
    conn = get_db_connection()
    cur  = conn.cursor(dictionary=True)
    try:
        cur.execute("SELECT phone FROM users WHERE id = %s", (uid,))
        target = cur.fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="User not found.")
        if target["phone"] in ADMIN_PHONES:
            raise HTTPException(status_code=400, detail="Cannot delete an admin account.")
        cur.execute("DELETE FROM users WHERE id = %s", (uid,))
        conn.commit()
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cur.close()
        conn.close()
