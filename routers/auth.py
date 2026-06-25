"""
Authentication Router
Register, Login with username + password.
Passwords are hashed with bcrypt. Tokens are real JWTs.
"""
from fastapi import APIRouter, HTTPException, status, Depends
from pydantic import BaseModel, Field
from database import get_connection
from auth import hash_password, verify_password, create_access_token, get_current_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Authentication"])


# ── Request Models ────────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    name:     str = Field(..., min_length=1, max_length=100)
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


class LoginRequest(BaseModel):
    username: str
    password: str


# ── Register ──────────────────────────────────────────────────────────────────
@router.post("/register")
def register(body: RegisterRequest):
    """Register a new user with a unique username."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Check if username already exists
        cursor.execute("SELECT id FROM users WHERE username = %s", (body.username,))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already taken. Please choose another.",
            )

        hashed = hash_password(body.password)
        cursor.execute(
            "INSERT INTO users (name, username, password) VALUES (%s, %s, %s)",
            (body.name, body.username, hashed),
        )
        conn.commit()
        return {"success": True, "message": "Registration successful. Please log in."}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Register error: {e}")
        conn.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed. Please try again.",
        )
    finally:
        cursor.close()
        conn.close()


# ── Login ─────────────────────────────────────────────────────────────────────
@router.post("/login")
def login(body: LoginRequest):
    """Login with username + password. Returns a signed JWT access token."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE username = %s", (body.username,))
        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this username.",
            )

        if not verify_password(body.password, user["password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect password.",
            )

        token = create_access_token(user["id"])

        return {
            "success": True,
            "token": token,
            "user": {
                "id":       user["id"],
                "name":     user["name"],
                "username": user["username"],
            },
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed. Please try again.",
        )
    finally:
        cursor.close()
        conn.close()


# ── Profile ───────────────────────────────────────────────────────────────────
@router.get("/profile")
def get_profile_by_id(user_id: int):
    """Get basic profile info by user_id (used internally)."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, name, username, created_at FROM users WHERE id = %s",
            (user_id,)
        )
        user = cursor.fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")
        return user
    finally:
        cursor.close()
        conn.close()


# ── Change Password ───────────────────────────────────────────────────────────
class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6)


@router.post("/change-password")
def change_password(
    body: ChangePasswordRequest,
    user_id: int = Depends(get_current_user),
):
    """Change the authenticated user's password after verifying the current one."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT password FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        if not verify_password(body.current_password, row["password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Current password is incorrect.",
            )
        new_hashed = hash_password(body.new_password)
        cursor.execute(
            "UPDATE users SET password = %s WHERE id = %s",
            (new_hashed, user_id),
        )
        conn.commit()
        return {"success": True, "message": "Password updated successfully."}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Change password error: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to update password.")
    finally:
        cursor.close()
        conn.close()


# ── Change Username ───────────────────────────────────────────────────────────
class ChangeUsernameRequest(BaseModel):
    new_username: str = Field(..., min_length=3, max_length=50)
    password: str


@router.post("/change-username")
def change_username(
    body: ChangeUsernameRequest,
    user_id: int = Depends(get_current_user),
):
    """Change the authenticated user's username after verifying their password."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT username, password FROM users WHERE id = %s", (user_id,)
        )
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        if not verify_password(body.password, row["password"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Password is incorrect.",
            )
        # Check uniqueness
        cursor.execute(
            "SELECT id FROM users WHERE username = %s AND id != %s",
            (body.new_username, user_id),
        )
        if cursor.fetchone():
            raise HTTPException(
                status_code=409,
                detail="Username already taken. Please choose another.",
            )
        cursor.execute(
            "UPDATE users SET username = %s WHERE id = %s",
            (body.new_username, user_id),
        )
        conn.commit()
        return {
            "success": True,
            "message": "Username updated successfully.",
            "username": body.new_username,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Change username error: {e}")
        conn.rollback()
        raise HTTPException(status_code=500, detail="Failed to update username.")
    finally:
        cursor.close()
        conn.close()
