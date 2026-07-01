"""
Database connection module — PostgreSQL (Supabase).
Uses psycopg2 with a simple connection-per-request pattern.
"""
import psycopg2
import psycopg2.extras          # RealDictCursor (returns rows as dicts)
from dotenv import load_dotenv
import os
import logging

logger = logging.getLogger(__name__)

# Load .env from project root
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

# ── Database config from environment variables ────────────────────────────────
db_config = {
    "host":     os.getenv("DB_HOST"),
    "user":     os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "dbname":   os.getenv("DB_NAME", "postgres"),
    "port":     int(os.getenv("DB_PORT", 5432)),
    "sslmode":  os.getenv("DB_SSLMODE", "require"),   # Supabase requires SSL
}

# ── Test connection on startup ─────────────────────────────────────────────────
try:
    _test = psycopg2.connect(**db_config)
    _test.close()
    print("[OK] Database connected successfully")
except Exception as e:
    print(f"[ERROR] Database connection failed: {e}")


def get_connection():
    """Open and return a new psycopg2 connection.
    Always close it in a finally block after use.
    """
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except Exception as e:
        logger.error(f"Failed to get DB connection: {e}")
        raise RuntimeError("Database connection unavailable.") from e


# Alias so both naming conventions work across routers
get_db_connection = get_connection
