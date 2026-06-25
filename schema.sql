-- ================================================================
-- Budget Tracker Database Schema v3
-- Changes from v2:
--   - users: phone replaced with username
--   - categories: now user-specific (user_id required, type removed)
--   - budgets: month replaced with start_date + end_date, added alert_threshold
--   - incomes table: REMOVED
--   - recurring_transactions: type column still present but always 'expense'
-- ================================================================

CREATE DATABASE IF NOT EXISTS budget_tracker
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE budget_tracker;

-- ── USERS ──────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    username   VARCHAR(50)  NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,           -- bcrypt hashed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_username (username)
);

-- ── CATEGORIES (user-specific, expense only) ───────────────────────────────
CREATE TABLE IF NOT EXISTS categories (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    user_id    INT          NOT NULL,
    name       VARCHAR(100) NOT NULL,
    icon       VARCHAR(50)  DEFAULT '💸',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY unique_user_category (user_id, name),
    INDEX idx_user (user_id)
);

-- ── EXPENSES ──────────────────────────────────────────────────────────────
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

-- ── BUDGETS (start_date + end_date instead of month) ──────────────────────
CREATE TABLE IF NOT EXISTS budgets (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL,
    category_id     INT NOT NULL,
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    amount          DECIMAL(10, 2) NOT NULL,
    alert_threshold TINYINT UNSIGNED NOT NULL DEFAULT 80,  -- percentage 1–100
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)     REFERENCES users(id)      ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    INDEX idx_user_dates (user_id, start_date, end_date)
);

-- ── RECURRING TRANSACTIONS (expense only) ─────────────────────────────────
CREATE TABLE IF NOT EXISTS recurring_transactions (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT NOT NULL,
    type           ENUM('expense') NOT NULL DEFAULT 'expense',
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

-- ================================================================
-- MIGRATION NOTES (if upgrading from v2)
-- ================================================================
-- 1. Add username column to users:
--    ALTER TABLE users ADD COLUMN username VARCHAR(50) UNIQUE AFTER name;
--    UPDATE users SET username = CONCAT('user_', id) WHERE username IS NULL;
--    ALTER TABLE users ALTER COLUMN username SET NOT NULL;
--
-- 2. Drop phone column from users (after updating all accounts):
--    ALTER TABLE users DROP COLUMN phone;
--
-- 3. Drop the old incomes table:
--    DROP TABLE IF EXISTS incomes;
--
-- 4. Rebuild categories as user-specific:
--    ALTER TABLE categories ADD COLUMN user_id INT AFTER id;
--    ALTER TABLE categories DROP COLUMN type;
--    (migrate existing categories per user as needed)
--
-- 5. Rebuild budgets to use start_date/end_date:
--    ALTER TABLE budgets ADD COLUMN start_date DATE NOT NULL DEFAULT '2025-01-01' AFTER category_id;
--    ALTER TABLE budgets ADD COLUMN end_date DATE NOT NULL DEFAULT '2025-01-31' AFTER start_date;
--    ALTER TABLE budgets ADD COLUMN alert_threshold TINYINT UNSIGNED NOT NULL DEFAULT 80;
--    ALTER TABLE budgets DROP COLUMN month;
-- ================================================================
