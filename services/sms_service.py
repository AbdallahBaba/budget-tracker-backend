"""
SMS / OTP Service.

In SANDBOX mode (AT_USERNAME == 'sandbox'):
  - Generates OTP and prints it to console instead of sending SMS.
  - This avoids SSL issues with Africa's Talking sandbox on Windows.
  - Returns the OTP so it can be stored and verified normally.

In PRODUCTION mode (real AT_USERNAME):
  - Sends real SMS via Africa's Talking API.
  - Falls back to console print if SSL fails.
"""
import random
import os
import logging
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

logger = logging.getLogger(__name__)

AT_USERNAME = os.getenv("AT_USERNAME", "sandbox").strip()
AT_API_KEY  = os.getenv("AT_API_KEY",  "").strip()

# ─── Is this a sandbox / dev environment? ─────────────────────
IS_SANDBOX = (AT_USERNAME == "sandbox")


def send_otp(phone: str) -> int:
    """
    Generate a 6-digit OTP.
    - Sandbox mode: print OTP to server console (no real SMS).
    - Production mode: send real SMS via Africa's Talking.
    Returns the OTP integer so the router can store it.
    """
    otp = random.randint(100000, 999999)
    message = f"Your Budget Tracker OTP is: {otp}. Valid for 5 minutes. Do not share it."

    if IS_SANDBOX:
        # ── SANDBOX / DEV MODE ──────────────────────────────────
        # Skip actual SMS to avoid Windows SSL issues.
        # The OTP is printed to the server console.
        print(f"\n{'='*50}")
        print(f"  [SANDBOX OTP] Phone : {phone}")
        print(f"  [SANDBOX OTP] Code  : {otp}")
        print(f"  [SANDBOX OTP] Msg   : {message}")
        print(f"{'='*50}\n")
        logger.info(f"[SANDBOX] OTP for {phone}: {otp}")
        return otp

    # ── PRODUCTION MODE ─────────────────────────────────────────
    # Try Africa's Talking SDK; fall back to console on failure.
    try:
        import africastalking
        africastalking.initialize(AT_USERNAME, AT_API_KEY)
        sms = africastalking.SMS
        response = sms.send(message, [phone])
        logger.info(f"AT SMS response: {response}")
        print(f"SMS sent: {response}")
        return otp
    except Exception as e:
        logger.error(f"AT SMS failed: {e}")
        # Fallback: print to console so dev can still test
        print(f"\n[OTP FALLBACK] Could not send SMS: {e}")
        print(f"[OTP FALLBACK] Phone={phone}  Code={otp}")
        return otp
