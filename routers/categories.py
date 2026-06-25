"""
Categories Router
Categories are now user-specific (each user manages their own expense categories).
"""
from fastapi import APIRouter, Depends, HTTPException, status
from database import get_db_connection
from auth import get_current_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=list)
async def get_categories(user_id: int = Depends(get_current_user)):
    """Get all categories for the current user (expense type only)."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, name, icon FROM categories WHERE user_id = %s ORDER BY name",
            (user_id,),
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
    icon: str = "💸",
    user_id: int = Depends(get_current_user),
):
    """Create a new expense category for the current user."""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Check for duplicate name for this user
        cursor.execute(
            "SELECT id FROM categories WHERE user_id = %s AND LOWER(name) = LOWER(%s)",
            (user_id, name),
        )
        if cursor.fetchone():
            raise HTTPException(status_code=409, detail="Category name already exists.")

        cursor.execute(
            "INSERT INTO categories (user_id, name, icon) VALUES (%s, %s, %s)",
            (user_id, name, icon),
        )
        conn.commit()
        return {"success": True, "id": cursor.lastrowid}
    except HTTPException:
        raise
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


@router.put("/categories/{category_id}", response_model=dict)
async def update_category(
    category_id: int,
    name: str,
    icon: str = "💸",
    user_id: int = Depends(get_current_user),
):
    """Update a category (only owner can update)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE categories SET name = %s, icon = %s WHERE id = %s AND user_id = %s",
            (name, icon, category_id, user_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Category not found.")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating category: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update category",
        )
    finally:
        cursor.close()
        conn.close()


@router.delete("/categories/{category_id}", response_model=dict)
async def delete_category(
    category_id: int,
    user_id: int = Depends(get_current_user),
):
    """Delete a category (only owner can delete)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM categories WHERE id = %s AND user_id = %s",
            (category_id, user_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Category not found.")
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
