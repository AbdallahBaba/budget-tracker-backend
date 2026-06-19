-- ================================================================
-- Budget Tracker Database Schema — RECONCILED v3
-- Matches the live database structure.
-- Run ONLY the "MISSING TABLES" section if DB already exists,
-- or run the full script on a fresh database.
-- ================================================================

CREATE DATABASE IF NOT EXISTS budget_tracker
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE budget_tracker;

-- ──────────────────────────────────────────────────────────────
-- USERS  (already exists — kept for reference / fresh installs)
-- ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100)  NOT NULL,
    phone      VARCHAR(20)   NOT NULL UNIQUE,
    password   VARCHAR(255)  NOT NULL,          -- bcrypt hashed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_phone (phone)
);

-- ──────────────────────────────────────────────────────────────
-- CATEGORIES  (already exists — kept for reference / fresh installs)
-- Global categories only (no user_id). Includes icon emoji column.
-- ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS categories (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100)  NOT NULL,
    type       ENUM('income', 'expense') NOT NULL,
    icon       VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_type (type)
);

-- ──────────────────────────────────────────────────────────────
-- INCOMES  *** MISSING — CREATE THIS ***
-- ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS incomes (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    category_id INT,
    amount      DECIMAL(12, 2) NOT NULL,
    source      VARCHAR(255),
    date        DATE NOT NULL,
    note        TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(id)      ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    INDEX idx_user_date     (user_id, date),
    INDEX idx_user_category (user_id, category_id)
);

-- ──────────────────────────────────────────────────────────────
-- EXPENSES  *** MISSING — CREATE THIS ***
-- ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS expenses (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    category_id INT,
    amount      DECIMAL(12, 2) NOT NULL,
    date        DATE NOT NULL,
    note        TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(id)      ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    INDEX idx_user_date     (user_id, date),
    INDEX idx_user_category (user_id, category_id)
);

-- ──────────────────────────────────────────────────────────────
-- BUDGETS  (already exists — kept for reference / fresh installs)
-- NOTE: month is VARCHAR(7) stored as 'YYYY-MM' (e.g. '2025-06')
--       category_id is NOT NULL
-- ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS budgets (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT NOT NULL,
    category_id INT NOT NULL,
    month       VARCHAR(7)     NOT NULL,         -- 'YYYY-MM'
    amount      DECIMAL(10, 2) NOT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(id)      ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE KEY unique_budget (user_id, category_id, month),
    INDEX idx_user_month (user_id, month)
);

-- ──────────────────────────────────────────────────────────────
-- RECURRING TRANSACTIONS  *** MISSING — CREATE THIS ***
-- ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS recurring_transactions (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT NOT NULL,
    type           ENUM('income', 'expense') NOT NULL,
    category_id    INT,
    amount         DECIMAL(12, 2) NOT NULL,
    description    TEXT,
    frequency      ENUM('daily', 'weekly', 'monthly', 'yearly') NOT NULL,
    start_date     DATE NOT NULL,
    end_date       DATE,
    last_generated DATE,
    created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(id)      ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    INDEX idx_user_active (user_id, end_date)
);

-- ──────────────────────────────────────────────────────────────
-- SEED DEFAULT CATEGORIES
-- Only inserts if table is empty (safe to run multiple times)
-- ──────────────────────────────────────────────────────────────
INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Salary' AS name, 'income' AS type, '💰' AS icon) t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Salary' AND type = 'income');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Freelance', 'income', '💻') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Freelance' AND type = 'income');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Business', 'income', '📈') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Business' AND type = 'income');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Investment', 'income', '📊') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Investment' AND type = 'income');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Gift', 'income', '🎁') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Gift' AND type = 'income');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Other Income', 'income', '💵') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Other Income' AND type = 'income');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Food & Dining', 'expense', '🍔') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Food & Dining' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Transportation', 'expense', '🚗') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Transportation' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Shopping', 'expense', '🛒') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Shopping' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Entertainment', 'expense', '🎬') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Entertainment' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Utilities', 'expense', '💡') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Utilities' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Healthcare', 'expense', '🏥') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Healthcare' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Education', 'expense', '📚') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Education' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Rent', 'expense', '🏠') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Rent' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Savings', 'expense', '🏦') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Savings' AND type = 'expense');

INSERT INTO categories (name, type, icon)
SELECT * FROM (SELECT 'Other Expense', 'expense', '💸') t
WHERE NOT EXISTS (SELECT 1 FROM categories WHERE name = 'Other Expense' AND type = 'expense');
