"""
Database connection module.
Uses MySQL connection pooling.
"""
import mysql.connector
from mysql.connector import pooling
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

# Database configuration
db_config = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "user":     os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "1558"),
    "database": os.getenv("DB_NAME", "budget_tracker"),
    "port":     int(os.getenv("DB_PORT", 3306)),
}

connection_pool = None

# Create connection pool
try:
    connection_pool = pooling.MySQLConnectionPool(
        pool_name="budget_pool",
        pool_size=10,
        **db_config
    )
    print("[OK] Database connected successfully")
except Exception as e:
    print(f"[ERROR] Database connection failed: {e}")


def get_connection():
    """Get a connection from the pool."""
    if connection_pool is None:
        raise RuntimeError("Database connection pool is not available.")
    return connection_pool.get_connection()


# Alias so both naming conventions work
get_db_connection = get_connection
