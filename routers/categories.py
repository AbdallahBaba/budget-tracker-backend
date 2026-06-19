"""
Categories Router
Categories are global (no user_id). The live DB has an 'icon' column.
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from database import get_db_connection
from auth import get_current_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=list)
async def get_categories(
    category_type: str = Query(None, description="Filter by type: income or expense"),
    user_id: int = Depends(get_current_user),
):
    """Get all global categories, optionally filtered by type."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        if category_type:
            cursor.execute(
                "SELECT id, name, type, icon FROM categories WHERE type = %s ORDER BY name",
                (category_type,),
            )
        else:
            cursor.execute(
                "SELECT id, name, type, icon FROM categories ORDER BY type, name"
            )
        return cursor.fetchall()
    except Exception as e:
        logger.error(f"Error fetching categories: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch categories",
        )
    finally:
        cursor.close()
        conn.close()


@router.post("/categories", response_model=dict)
async def create_category(
    name: str,
    type: str,
    icon: str = "💰",
    user_id: int = Depends(get_current_user),
):
    """Create a new global category."""
    if type not in ("income", "expense"):
        raise HTTPException(status_code=400, detail="type must be 'income' or 'expense'")
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO categories (name, type, icon) VALUES (%s, %s, %s)",
            (name, type, icon),
        )
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}
    except Exception as e:
        logger.error(f"Error creating category: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create category",
        )
    finally:
        cursor.close()
        conn.close()


@router.delete("/categories/{category_id}", response_model=dict)
async def delete_category(
    category_id: int,
    user_id: int = Depends(get_current_user),
):
    """Delete a category."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM categories WHERE id = %s", (category_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Category not found")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting category: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete category",
        )
    finally:
        cursor.close()
        conn.close()
