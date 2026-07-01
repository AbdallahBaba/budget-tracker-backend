"""
Budget Tracker Backend — startup script.

Run with:  python run.py   →  http://0.0.0.0:8000
"""
import os
import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info",
    )
