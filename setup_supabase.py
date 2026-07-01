"""
Supabase setup script — creates all tables and seeds admin accounts.
Run once: python setup_supabase.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

cfg = dict(
    host     = os.getenv("DB_HOST"),
    user     = os.getenv("DB_USER"),
    password = os.getenv("DB_PASSWORD"),
    dbname   = os.getenv("DB_NAME", "postgres"),
    port     = int(os.getenv("DB_PORT", 6543)),
    sslmode  = os.getenv("DB_SSLMODE", "require"),
)

print("Connecting to Supabase ...")
conn = psycopg2.connect(**cfg)
conn.autocommit = True
cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
print("Connected OK\n")

# ── 1. Create tables ──────────────────────────────────────────────────────────
print("[1] Creating tables ...")

TABLES = {
    "users": """
        CREATE TABLE IF NOT EXISTS users (
            id         SERIAL PRIMARY KEY,
            name       VARCHAR(100) NOT NULL,
            username   VARCHAR(50)  NOT NULL UNIQUE,
            password   VARCHAR(255) NOT NULL,
            created_at TIMESTAMPTZ  DEFAULT NOW()
        )
    """,
    "categories": """
        CREATE TABLE IF NOT EXISTS categories (
            id         SERIAL PRIMARY KEY,
            user_id    INT          NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name       VARCHAR(100) NOT NULL,
            icon       VARCHAR(50)  DEFAULT '💸',
            created_at TIMESTAMPTZ  DEFAULT NOW(),
            UNIQUE (user_id, name)
        )
    """,
    "expenses": """
        CREATE TABLE IF NOT EXISTS expenses (
            id          SERIAL PRIMARY KEY,
            user_id     INT            NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            category_id INT            REFERENCES categories(id) ON DELETE SET NULL,
            amount      NUMERIC(12, 2) NOT NULL,
            date        DATE           NOT NULL,
            note        TEXT,
            created_at  TIMESTAMPTZ    DEFAULT NOW(),
            updated_at  TIMESTAMPTZ    DEFAULT NOW()
        )
    """,
    "budgets": """
        CREATE TABLE IF NOT EXISTS budgets (
            id              SERIAL PRIMARY KEY,
            user_id         INT            NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            category_id     INT            NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
            start_date      DATE           NOT NULL,
            end_date        DATE           NOT NULL,
            amount          NUMERIC(10, 2) NOT NULL,
            alert_threshold SMALLINT       NOT NULL DEFAULT 80,
            created_at      TIMESTAMPTZ    DEFAULT NOW()
        )
    """,
    "recurring_transactions": """
        CREATE TABLE IF NOT EXISTS recurring_transactions (
            id             SERIAL PRIMARY KEY,
            user_id        INT            NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            type           VARCHAR(10)    NOT NULL DEFAULT 'expense',
            category_id    INT            REFERENCES categories(id) ON DELETE SET NULL,
            amount         NUMERIC(12, 2) NOT NULL,
            description    TEXT,
            frequency      VARCHAR(10)    NOT NULL,
            start_date     DATE           NOT NULL,
            end_date       DATE,
            last_generated DATE,
            created_at     TIMESTAMPTZ    DEFAULT NOW(),
            updated_at     TIMESTAMPTZ    DEFAULT NOW()
        )
    """,
}

for name, sql in TABLES.items():
    try:
        cur.execute(sql)
        print(f"   OK  {name}")
    except Exception as e:
        print(f"   ERR {name}: {e}")

# ── 2. Create indexes ─────────────────────────────────────────────────────────
print("\n[2] Creating indexes ...")
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_username      ON users      (username)",
    "CREATE INDEX IF NOT EXISTS idx_cat_user      ON categories (user_id)",
    "CREATE INDEX IF NOT EXISTS idx_exp_user_date ON expenses   (user_id, date)",
    "CREATE INDEX IF NOT EXISTS idx_exp_user_cat  ON expenses   (user_id, category_id)",
    "CREATE INDEX IF NOT EXISTS idx_bud_user_dates ON budgets   (user_id, start_date, end_date)",
    "CREATE INDEX IF NOT EXISTS idx_rec_user      ON recurring_transactions (user_id, end_date)",
]
for idx in INDEXES:
    try:
        cur.execute(idx)
        print(f"   OK  {idx.split('idx_')[1].split(' ')[0]}")
    except Exception as e:
        print(f"   SKIP: {e}")

# ── 3. Seed admin accounts ────────────────────────────────────────────────────
print("\n[3] Seeding admin accounts ...")
from auth import hash_password, verify_password

ADMINS = [
    ("Baba", "Baba", "11558800"),
    ("Hali", "Hali", "12345678"),
]

for name, username, password in ADMINS:
    cur.execute("SELECT id, password FROM users WHERE username = %s", (username,))
    row = cur.fetchone()
    if row is None:
        hashed = hash_password(password)
        cur.execute(
            "INSERT INTO users (name, username, password) VALUES (%s, %s, %s)",
            (name, username, hashed)
        )
        print(f"   CREATED  {name} / {username}")
    else:
        hashed = hash_password(password)
        cur.execute("UPDATE users SET password = %s WHERE id = %s", (hashed, row["id"]))
        ok = verify_password(password, hashed)
        print(f"   UPDATED  {name} / {username}  verify={ok}")

# ── 4. Final check ────────────────────────────────────────────────────────────
print("\n[4] Tables in database:")
cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
for row in cur.fetchall():
    print(f"   - {row['tablename']}")

print("\n[5] User count:")
cur.execute("SELECT COUNT(*) AS c FROM users")
print(f"   {cur.fetchone()['c']} users")

cur.close()
conn.close()
print("\nSetup complete! Your Supabase database is ready.\n")
