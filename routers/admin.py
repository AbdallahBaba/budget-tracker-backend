"""
Admin Router — PostgreSQL version.
MySQL date functions replaced with PostgreSQL equivalents:
  DATE_SUB(NOW(), INTERVAL 30 DAY)  →  NOW() - INTERVAL '30 days'
  DATE_SUB(CURDATE(), INTERVAL 6 MONTH) → CURRENT_DATE - INTERVAL '6 months'
  LEFT(date, 7) → TO_CHAR(date, 'YYYY-MM')
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel as PydanticModel, Field
import psycopg2.extras
from database import get_db_connection
from auth import get_current_user
import logging

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Admin"])

ADMIN_USERNAMES = {"Baba", "Hali"}


def _require_admin(user_id: int = Depends(get_current_user)) -> int:
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cur.execute("SELECT username FROM users WHERE id = %s", (user_id,))
        row = cur.fetchone()
        if not row or row["username"] not in ADMIN_USERNAMES:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin access restricted.",
            )
        return user_id
    finally:
        cur.close()
        conn.close()


@router.get("/admin/overview")
def admin_overview(admin_id: int = Depends(_require_admin)):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cur.execute("SELECT COUNT(*) AS total FROM users")
        total_users = cur.fetchone()["total"]

        cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE created_at >= NOW() - INTERVAL '30 days'")
        new_users_30d = cur.fetchone()["cnt"]

        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(amount), 0) AS total FROM expenses")
        exp = dict(cur.fetchone())

        cur.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(amount), 0) AS total FROM budgets")
        bud = dict(cur.fetchone())

        cur.execute("""
            SELECT c.name AS category, SUM(e.amount) AS total, COUNT(e.id) AS count
            FROM expenses e JOIN categories c ON e.category_id = c.id
            GROUP BY c.id, c.name ORDER BY total DESC LIMIT 5
        """)
        top_cats = [dict(r) for r in cur.fetchall()]
        for r in top_cats:
            r["total"] = float(r["total"])

        cur.execute("""
            SELECT TO_CHAR(date, 'YYYY-MM') AS month, SUM(amount) AS expense
            FROM expenses
            WHERE date >= CURRENT_DATE - INTERVAL '6 months'
            GROUP BY TO_CHAR(date, 'YYYY-MM')
            ORDER BY month
        """)
        monthly_trend = [dict(r) for r in cur.fetchall()]
        for r in monthly_trend:
            r["expense"] = float(r["expense"])

        cur.execute("""
            SELECT id, name, username, created_at
            FROM users ORDER BY created_at DESC LIMIT 5
        """)
        recent_users = [dict(r) for r in cur.fetchall()]
        for r in recent_users:
            r["created_at"] = str(r["created_at"])

        cur.execute("""
            SELECT u.id, u.name, u.username,
                   (SELECT COUNT(*) FROM expenses WHERE user_id = u.id) AS expense_count,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE user_id = u.id) AS total_expense
            FROM users u ORDER BY u.id
        """)
        user_stats = [dict(r) for r in cur.fetchall()]
        for r in user_stats:
            r["total_expense"] = float(r["total_expense"])

        return {
            "users":       {"total": total_users, "new_30d": new_users_30d},
            "transactions": {
                "expense_count": exp["cnt"],
                "expense_total": float(exp["total"]),
            },
            "budgets":                {"count": bud["cnt"], "total": float(bud["total"])},
            "top_expense_categories": top_cats,
            "monthly_trend":          monthly_trend,
            "recent_users":           recent_users,
            "user_stats":             user_stats,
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
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cur.execute("""
            SELECT u.id, u.name, u.username, u.created_at,
                   (SELECT COUNT(*) FROM expenses WHERE user_id = u.id) AS expenses,
                   (SELECT COUNT(*) FROM budgets  WHERE user_id = u.id) AS budgets,
                   (SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE user_id = u.id) AS total_expense
            FROM users u ORDER BY u.created_at DESC
        """)
        users = [dict(r) for r in cur.fetchall()]
        for u in users:
            u["created_at"]    = str(u["created_at"])
            u["total_expense"] = float(u["total_expense"])
        return users
    finally:
        cur.close()
        conn.close()


@router.delete("/admin/users/{uid}")
def admin_delete_user(uid: int, admin_id: int = Depends(_require_admin)):
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cur.execute("SELECT username FROM users WHERE id = %s", (uid,))
        target = cur.fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="User not found.")
        if target["username"] in ADMIN_USERNAMES:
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


class UserCreate(PydanticModel):
    name:     str = Field(..., min_length=1, max_length=100)
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


@router.post("/admin/users")
def admin_create_user(body: UserCreate, admin_id: int = Depends(_require_admin)):
    from auth import hash_password
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    try:
        cur.execute("SELECT id FROM users WHERE username = %s", (body.username,))
        if cur.fetchone():
            raise HTTPException(status_code=409, detail="Username already registered.")
        hashed = hash_password(body.password)
        cur.execute(
            "INSERT INTO users (name, username, password) VALUES (%s, %s, %s) RETURNING id",
            (body.name, body.username, hashed),
        )
        new_id = cur.fetchone()["id"]
        conn.commit()
        return {"success": True, "id": new_id}
    except HTTPException:
        raise
    except Exception as e:
        conn.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        cur.close()
        conn.close()
