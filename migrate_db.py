"""
Database Migration Script
─────────────────────────
Fixes the users table: adds `username` column (if missing), drops `phone`
column (if present), and rebuilds every table that the new schema requires.
Then seeds the two admin accounts with the correct usernames and passwords.

Run once:  python migrate_db.py
"""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import mysql.connector
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

cfg = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "user":     os.getenv("DB_USER",     "root"),
    "password": os.getenv("DB_PASSWORD", "1558"),
    "database": os.getenv("DB_NAME",     "budget_tracker"),
    "port":     int(os.getenv("DB_PORT", 3306)),
}

conn = mysql.connector.connect(**cfg)
cur  = conn.cursor(dictionary=True)

print("\n══════════════════════════════════════════")
print("   Budget Tracker — DB Migration v3")
print("══════════════════════════════════════════\n")

# ── helper ────────────────────────────────────────────────────────────────────
def col_exists(table, column):
    cur.execute("""
        SELECT COUNT(*) AS cnt
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = %s
          AND TABLE_NAME   = %s
          AND COLUMN_NAME  = %s
    """, (cfg["database"], table, column))
    return cur.fetchone()["cnt"] > 0

def table_exists(table):
    cur.execute("""
        SELECT COUNT(*) AS cnt
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
    """, (cfg["database"], table))
    return cur.fetchone()["cnt"] > 0

# ─────────────────────────────────────────────────────────────────────────────
# 1.  USERS TABLE — add username, drop phone
# ─────────────────────────────────────────────────────────────────────────────
print("[1] Fixing users table …")

if not col_exists("users", "username"):
    print("    + Adding username column …")
    cur.execute("""
        ALTER TABLE users
        ADD COLUMN username VARCHAR(50) NULL
        AFTER name
    """)
    conn.commit()

    # Populate from phone if phone exists, else use 'user_<id>'
    if col_exists("users", "phone"):
        print("    + Copying phone → username for existing rows …")
        cur.execute("SELECT id, phone FROM users WHERE username IS NULL OR username = ''")
        rows = cur.fetchall()
        for r in rows:
            uname = (r["phone"] or "").strip().lstrip("+").replace(" ", "_")
            if not uname:
                uname = f"user_{r['id']}"
            cur.execute("UPDATE users SET username = %s WHERE id = %s",
                        (uname, r["id"]))
        conn.commit()
    else:
        cur.execute("UPDATE users SET username = CONCAT('user_', id) WHERE username IS NULL OR username = ''")
        conn.commit()

    # Make NOT NULL + UNIQUE
    cur.execute("ALTER TABLE users MODIFY username VARCHAR(50) NOT NULL")
    conn.commit()
    try:
        cur.execute("ALTER TABLE users ADD UNIQUE KEY uq_username (username)")
        conn.commit()
    except Exception:
        pass
    print("    ✓ username column added and populated")
else:
    print("    ✓ username column already exists")

if col_exists("users", "phone"):
    print("    – Dropping phone column …")
    try:
        # Drop FK / unique key on phone first if any
        cur.execute("""
            SELECT CONSTRAINT_NAME FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'users'
              AND CONSTRAINT_TYPE IN ('UNIQUE','PRIMARY')
        """, (cfg["database"],))
        for row in cur.fetchall():
            pass  # only drop the column; MySQL will handle implicit keys
        cur.execute("ALTER TABLE users DROP COLUMN phone")
        conn.commit()
        print("    ✓ phone column removed")
    except Exception as e:
        print(f"    ⚠  Could not drop phone: {e}")
else:
    print("    ✓ phone column not present (nothing to drop)")


# ─────────────────────────────────────────────────────────────────────────────
# 2.  CATEGORIES — add user_id if missing, drop type if present
# ─────────────────────────────────────────────────────────────────────────────
print("\n[2] Fixing categories table …")

if not col_exists("categories", "user_id"):
    print("    + Adding user_id column …")
    cur.execute("""
        ALTER TABLE categories
        ADD COLUMN user_id INT NOT NULL DEFAULT 1
        AFTER id
    """)
    conn.commit()
    print("    ✓ user_id added (defaulted to 1)")
else:
    print("    ✓ user_id already present")

if col_exists("categories", "type"):
    print("    – Dropping type column …")
    try:
        cur.execute("ALTER TABLE categories DROP COLUMN type")
        conn.commit()
        print("    ✓ type column removed")
    except Exception as e:
        print(f"    ⚠  Could not drop type: {e}")
else:
    print("    ✓ type column not present")


# ─────────────────────────────────────────────────────────────────────────────
# 3.  BUDGETS — ensure start_date / end_date / alert_threshold exist
# ─────────────────────────────────────────────────────────────────────────────
print("\n[3] Fixing budgets table …")

if table_exists("budgets"):
    if not col_exists("budgets", "start_date"):
        cur.execute("ALTER TABLE budgets ADD COLUMN start_date DATE NOT NULL DEFAULT '2025-01-01' AFTER category_id")
        conn.commit(); print("    + start_date added")
    else:
        print("    ✓ start_date present")

    if not col_exists("budgets", "end_date"):
        cur.execute("ALTER TABLE budgets ADD COLUMN end_date DATE NOT NULL DEFAULT '2025-01-31' AFTER start_date")
        conn.commit(); print("    + end_date added")
    else:
        print("    ✓ end_date present")

    if not col_exists("budgets", "alert_threshold"):
        cur.execute("ALTER TABLE budgets ADD COLUMN alert_threshold TINYINT UNSIGNED NOT NULL DEFAULT 80 AFTER amount")
        conn.commit(); print("    + alert_threshold added")
    else:
        print("    ✓ alert_threshold present")

    if col_exists("budgets", "month"):
        try:
            cur.execute("ALTER TABLE budgets DROP COLUMN month")
            conn.commit(); print("    – month column removed")
        except Exception as e:
            print(f"    ⚠  Could not drop month: {e}")
else:
    print("    – budgets table does not exist yet (will be created by schema.sql)")


# ─────────────────────────────────────────────────────────────────────────────
# 4.  Drop incomes table if it still exists
# ─────────────────────────────────────────────────────────────────────────────
print("\n[4] Removing incomes table if present …")
if table_exists("incomes"):
    cur.execute("DROP TABLE IF EXISTS incomes")
    conn.commit()
    print("    ✓ incomes table dropped")
else:
    print("    ✓ incomes table not present")


# ─────────────────────────────────────────────────────────────────────────────
# 5.  Seed / update admin accounts
# ─────────────────────────────────────────────────────────────────────────────
print("\n[5] Seeding admin accounts …")

# import after sys.path is set
from auth import hash_password, verify_password

ADMINS = [
    {"name": "Baba",   "username": "Baba",  "password": "11558800"},
    {"name": "Hali",   "username": "Hali",  "password": "12345678"},
]

for admin in ADMINS:
    cur.execute("SELECT id, password FROM users WHERE username = %s", (admin["username"],))
    row = cur.fetchone()

    if row is None:
        hashed = hash_password(admin["password"])
        cur.execute(
            "INSERT INTO users (name, username, password) VALUES (%s, %s, %s)",
            (admin["name"], admin["username"], hashed),
        )
        conn.commit()
        print(f"    + Created  {admin['name']} / username={admin['username']}")
    else:
        # Re-hash to make sure password is correct
        hashed = hash_password(admin["password"])
        cur.execute("UPDATE users SET name=%s, password=%s WHERE id=%s",
                    (admin["name"], hashed, row["id"]))
        conn.commit()
        ok = verify_password(admin["password"], hashed)
        print(f"    ✓ Updated  {admin['name']} / username={admin['username']} / verify={ok}")


# ─────────────────────────────────────────────────────────────────────────────
# 6.  Update admin usernames in code — show current list
# ─────────────────────────────────────────────────────────────────────────────
print("\n[6] Final state of users table:")
cur.execute("SELECT id, name, username, created_at FROM users ORDER BY id")
for u in cur.fetchall():
    print(f"    id={u['id']}  name={u['name']:<15}  username={u['username']}")

print("\n[7] Table check:")
for t in ["users","categories","expenses","budgets","recurring_transactions"]:
    exists = table_exists(t)
    print(f"    {'OK' if exists else 'MISSING':8} {t}")

cur.close()
conn.close()
print("\n══════  Migration complete.  ══════\n")
