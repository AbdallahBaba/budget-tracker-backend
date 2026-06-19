"""
Budget Tracker Backend — startup script.

Local:  python run.py              → http://0.0.0.0:8000
Cloud:  PORT env variable is used automatically (Railway, Render, etc.)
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
