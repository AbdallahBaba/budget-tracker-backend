-- ================================================================
-- Budget Tracker — PostgreSQL Schema (Supabase)
-- Run this in Supabase SQL Editor to create all tables.
-- ================================================================

-- ── USERS ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id         SERIAL PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    username   VARCHAR(50)  NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ  DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_username ON users (username);

-- ── CATEGORIES (user-specific) ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS categories (
    id         SERIAL PRIMARY KEY,
    user_id    INT          NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       VARCHAR(100) NOT NULL,
    icon       VARCHAR(50)  DEFAULT '💸',
    created_at TIMESTAMPTZ  DEFAULT NOW(),
    UNIQUE (user_id, name)
);
CREATE INDEX IF NOT EXISTS idx_cat_user ON categories (user_id);

-- ── EXPENSES ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS expenses (
    id          SERIAL PRIMARY KEY,
    user_id     INT            NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INT            REFERENCES categories(id) ON DELETE SET NULL,
    amount      NUMERIC(12, 2) NOT NULL,
    date        DATE           NOT NULL,
    note        TEXT,
    created_at  TIMESTAMPTZ    DEFAULT NOW(),
    updated_at  TIMESTAMPTZ    DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_exp_user_date ON expenses (user_id, date);
CREATE INDEX IF NOT EXISTS idx_exp_user_cat  ON expenses (user_id, category_id);

-- ── BUDGETS ───────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS budgets (
    id              SERIAL PRIMARY KEY,
    user_id         INT            NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id     INT            NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    start_date      DATE           NOT NULL,
    end_date        DATE           NOT NULL,
    amount          NUMERIC(10, 2) NOT NULL,
    alert_threshold SMALLINT       NOT NULL DEFAULT 80,
    created_at      TIMESTAMPTZ    DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_bud_user_dates ON budgets (user_id, start_date, end_date);

-- ── RECURRING TRANSACTIONS ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS recurring_transactions (
    id             SERIAL PRIMARY KEY,
    user_id        INT            NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type           VARCHAR(10)    NOT NULL DEFAULT 'expense',
    category_id    INT            REFERENCES categories(id) ON DELETE SET NULL,
    amount         NUMERIC(12, 2) NOT NULL,
    description    TEXT,
    frequency      VARCHAR(10)    NOT NULL,  -- daily, weekly, monthly, yearly
    start_date     DATE           NOT NULL,
    end_date       DATE,
    last_generated DATE,
    created_at     TIMESTAMPTZ    DEFAULT NOW(),
    updated_at     TIMESTAMPTZ    DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_rec_user ON recurring_transactions (user_id, end_date);

-- ── Seed admin users (run after schema creation) ──────────────────────────
-- Passwords are bcrypt hashed — set via the app or setup script.
-- Uncomment and update the hashes after running setup_db.py locally once.
-- INSERT INTO users (name, username, password) VALUES
--   ('Baba', 'Baba', '$2b$12$...hash...'),
--   ('Hali', 'Hali', '$2b$12$...hash...')
-- ON CONFLICT (username) DO NOTHING;
