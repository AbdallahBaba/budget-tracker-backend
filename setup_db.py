"""
Budget Tracker — DB setup & health check.
Run once before starting the server:
    python setup_db.py

This script:
1. Verifies DB connection
2. Creates any missing tables
3. Seeds default categories if empty
4. Seeds/re-hashes the user accounts
5. Confirms all logins work
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from database import get_connection, connection_pool
from auth import hash_password, verify_password

if connection_pool is None:
    print("[FATAL] Cannot connect to database. Check .env credentials.")
    sys.exit(1)

conn = get_connection()
cur  = conn.cursor(dictionary=True)

# ── 1. Create missing tables ───────────────────────────────────────────
print("\n[1] Creating tables if missing...")

tables = {
    "expenses": """
        CREATE TABLE IF NOT EXISTS expenses (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            category_id INT,
            amount DECIMAL(12,2) NOT NULL,
            date DATE NOT NULL,
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
            INDEX idx_exp_user_date (user_id, date)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    "budgets": """
        CREATE TABLE IF NOT EXISTS budgets (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            category_id INT NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE NOT NULL,
            amount DECIMAL(10,2) NOT NULL,
            alert_threshold TINYINT UNSIGNED NOT NULL DEFAULT 80,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
            INDEX idx_user_dates (user_id, start_date, end_date)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    "recurring_transactions": """
        CREATE TABLE IF NOT EXISTS recurring_transactions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            type ENUM('expense') NOT NULL DEFAULT 'expense',
            category_id INT,
            amount DECIMAL(12,2) NOT NULL,
            description TEXT,
            frequency ENUM('daily','weekly','monthly','yearly') NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE,
            last_generated DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
}

for name, sql in tables.items():
    try:
        cur.execute(sql)
        conn.commit()
        print(f"   OK  {name}")
    except Exception as e:
        print(f"   ERR {name}: {e}")

# ── 2. Seed categories if empty ────────────────────────────────────────
print("\n[2] Checking categories...")
cur.execute("SELECT COUNT(*) as cnt FROM categories")
cnt = cur.fetchone()["cnt"]

if cnt == 0:
    cats = [
        ("Food & Dining",  "restaurant"),
        ("Transportation", "directions_car"),
        ("Shopping",       "shopping_cart"),
        ("Entertainment",  "movie"),
        ("Utilities",      "bolt"),
        ("Healthcare",     "local_hospital"),
        ("Education",      "school"),
        ("Rent",           "home"),
        ("Savings",        "savings"),
        ("Other Expense",  "payments"),
    ]
    for name, icon in cats:
        cur.execute(
            "INSERT IGNORE INTO categories (name, icon) VALUES (%s,%s)",
            (name, icon)
        )
    conn.commit()
    print(f"   Seeded {len(cats)} default categories.")
else:
    print(f"   OK  {cnt} categories already exist.")

# ── 3. Seed/fix user accounts ──────────────────────────────────────────
print("\n[3] Checking user accounts...")

ACCOUNTS = [
    ("Babs",     "babs",     "11558800"),
    ("Halima",   "halima",   "12345678"),
    ("Baba",     "baba",     "11558800"),
    ("Abdallah", "abdallah", "11558800"),
    ("Adam",     "adam",     "123456789"),
]

for name, username, password in ACCOUNTS:
    cur.execute("SELECT id, password FROM users WHERE username = %s", (username,))
    user = cur.fetchone()

    if user is None:
        # Insert new user
        h = hash_password(password)
        cur.execute(
            "INSERT INTO users (name, username, password) VALUES (%s,%s,%s)",
            (name, username, h)
        )
        conn.commit()
        print(f"   CREATED  {name} ({username})")
    else:
        # Check if password verifies correctly
        if verify_password(password, user["password"]):
            print(f"   OK       {name} ({username}) — login works")
        else:
            # Password is stored wrong — re-hash it
            h = hash_password(password)
            cur.execute("UPDATE users SET password=%s WHERE id=%s", (h, user["id"]))
            conn.commit()
            ok = verify_password(password, h)
            print(f"   FIXED    {name} ({username}) — re-hashed, verify={ok}")

# ── 4. Final summary ───────────────────────────────────────────────────
print("\n[4] Final state:")
cur.execute("SHOW TABLES")
tbl_rows = cur.fetchall()
tables_list = [list(r.values())[0] for r in tbl_rows]
required = ["users","categories","expenses","budgets","recurring_transactions"]
for t in required:
    status = "OK" if t in tables_list else "MISSING"
    print(f"   {status:8} {t}")

cur.execute("SELECT COUNT(*) as c FROM users")
print(f"\n   Users:      {cur.fetchone()['c']}")
cur.execute("SELECT COUNT(*) as c FROM categories")
print(f"   Categories: {cur.fetchone()['c']}")

cur.close()
conn.close()

print("\n[DONE] Database is ready. Start the server with: python run.py\n")
