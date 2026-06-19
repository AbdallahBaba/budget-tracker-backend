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
    "incomes": """
        CREATE TABLE IF NOT EXISTS incomes (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            category_id INT,
            amount DECIMAL(12,2) NOT NULL,
            source VARCHAR(255),
            date DATE NOT NULL,
            note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
            INDEX idx_inc_user_date (user_id, date)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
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
    "recurring_transactions": """
        CREATE TABLE IF NOT EXISTS recurring_transactions (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            type ENUM('income','expense') NOT NULL,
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
        ("Salary",         "income",  "money"),
        ("Freelance",      "income",  "laptop"),
        ("Business",       "income",  "business"),
        ("Investment",     "income",  "trending_up"),
        ("Gift",           "income",  "card_giftcard"),
        ("Other Income",   "income",  "attach_money"),
        ("Food & Dining",  "expense", "restaurant"),
        ("Transportation", "expense", "directions_car"),
        ("Shopping",       "expense", "shopping_cart"),
        ("Entertainment",  "expense", "movie"),
        ("Utilities",      "expense", "bolt"),
        ("Healthcare",     "expense", "local_hospital"),
        ("Education",      "expense", "school"),
        ("Rent",           "expense", "home"),
        ("Savings",        "expense", "savings"),
        ("Other Expense",  "expense", "payments"),
    ]
    for name, typ, icon in cats:
        cur.execute(
            "INSERT IGNORE INTO categories (name, type, icon) VALUES (%s,%s,%s)",
            (name, typ, icon)
        )
    conn.commit()
    print(f"   Seeded {len(cats)} default categories.")
else:
    print(f"   OK  {cnt} categories already exist.")

# ── 3. Seed/fix user accounts ──────────────────────────────────────────
print("\n[3] Checking user accounts...")

ACCOUNTS = [
    ("Babs",     "0557817461",     "11558800"),   # Admin
    ("Halima",   "0551222845",     "12345678"),   # Admin
    ("Baba",     "+233205390602",  "11558800"),
    ("Abdallah", "0205390602",     "11558800"),
    ("Adam",     "+233244468202",  "123456789"),
]

for name, phone, password in ACCOUNTS:
    cur.execute("SELECT id, password FROM users WHERE phone = %s", (phone,))
    user = cur.fetchone()

    if user is None:
        # Insert new user
        h = hash_password(password)
        cur.execute(
            "INSERT INTO users (name, phone, password) VALUES (%s,%s,%s)",
            (name, phone, h)
        )
        conn.commit()
        print(f"   CREATED  {name} ({phone})")
    else:
        # Check if password verifies correctly
        if verify_password(password, user["password"]):
            print(f"   OK       {name} ({phone}) — login works")
        else:
            # Password is stored wrong — re-hash it
            h = hash_password(password)
            cur.execute("UPDATE users SET password=%s WHERE id=%s", (h, user["id"]))
            conn.commit()
            # Verify again
            ok = verify_password(password, h)
            print(f"   FIXED    {name} ({phone}) — re-hashed, verify={ok}")

# ── 4. Final summary ───────────────────────────────────────────────────
print("\n[4] Final state:")
cur.execute("SHOW TABLES")
tbl_rows = cur.fetchall()
tables_list = [list(r.values())[0] for r in tbl_rows]
required = ["users","categories","incomes","expenses","budgets","recurring_transactions"]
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
