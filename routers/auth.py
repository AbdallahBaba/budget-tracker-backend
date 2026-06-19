"""
Authentication Router
Register, Login, and OTP endpoints.
Passwords are hashed with bcrypt. Tokens are real JWTs.
"""
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from database import get_connection
from auth import hash_password, verify_password, create_access_token
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Authentication"])


# ─────────────────────────────────────────────
# REQUEST MODELS
# ─────────────────────────────────────────────
class RegisterRequest(BaseModel):
    name:     str = Field(..., min_length=1, max_length=100)
    phone:    str = Field(..., min_length=7, max_length=20)
    password: str = Field(..., min_length=6)


class LoginRequest(BaseModel):
    phone:    str
    password: str


# ─────────────────────────────────────────────
# REGISTER
# ─────────────────────────────────────────────
@router.post("/register")
def register(body: RegisterRequest):
    """Register a new user. Password is hashed before storage."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Check if phone already exists
        cursor.execute("SELECT id FROM users WHERE phone = %s", (body.phone,))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Phone number already registered.",
            )

        hashed = hash_password(body.password)
        cursor.execute(
            "INSERT INTO users (name, phone, password) VALUES (%s, %s, %s)",
            (body.name, body.phone, hashed),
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


# ─────────────────────────────────────────────
# LOGIN
# ─────────────────────────────────────────────
@router.post("/login")
def login(body: LoginRequest):
    """Login with phone + password. Returns a signed JWT access token."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE phone = %s", (body.phone,))
        user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with this phone number.",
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
                "id":    user["id"],
                "name":  user["name"],
                "phone": user["phone"],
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


# ─────────────────────────────────────────────
# GET CURRENT USER PROFILE
# ─────────────────────────────────────────────
@router.get("/profile")
def get_profile_by_id(user_id: int):
    """Get basic profile info by user_id (used internally)."""
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, phone, created_at FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")
        return user
    finally:
        cursor.close()
        conn.close()
