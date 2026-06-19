"""
OTP Router
Sandbox mode: OTP is returned in the response and printed to console.
Production mode: OTP is sent via Africa's Talking SMS.
"""
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from services.sms_service import send_otp, IS_SANDBOX
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["OTP"])

# In-memory OTP store: {phone: otp_code}
_otp_store: dict[str, str] = {}


class SendOTPRequest(BaseModel):
    phone: str


class VerifyOTPRequest(BaseModel):
    phone: str
    otp: str


@router.post("/send-otp")
def send_otp_endpoint(body: SendOTPRequest):
    """
    Generate and send OTP.
    - Sandbox: returns OTP in response (no real SMS).
    - Production: sends real SMS via Africa's Talking.
    """
    try:
        otp_code = send_otp(body.phone)
        _otp_store[body.phone] = str(otp_code)

        response = {
            "success": True,
            "message": f"OTP sent to {body.phone}",
        }

        # In sandbox, include the OTP in the response so the app can use it
        if IS_SANDBOX:
            response["otp_preview"] = str(otp_code)
            response["note"] = "SANDBOX MODE: Check server console for OTP code"

        return response

    except Exception as e:
        logger.error(f"OTP send error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to send OTP: {str(e)}",
        )


@router.post("/verify-otp")
def verify_otp(body: VerifyOTPRequest):
    """Verify the OTP code submitted by the user."""
    stored = _otp_store.get(body.phone)

    if stored is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No OTP was sent to this phone number. Please request a new one.",
        )

    if stored != body.otp.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect OTP code. Please try again.",
        )

    del _otp_store[body.phone]
    return {"success": True, "message": "OTP verified successfully."}
