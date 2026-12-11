-- ============================================================================
-- Stage 22: Schema & Basic SQL Documentation (MySQL 8.x & SQLite Reference)
-- Note: Django migrations remain the runtime DDL source of truth.
-- ============================================================================

-- A. Basic DDL Reference (MySQL 8.x target)
-- CREATE DATABASE IF NOT EXISTS digital_library_db
--   CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
-- USE digital_library_db;

-- Example normalized table creation demonstrating PRIMARY KEY, FOREIGN KEY,
-- UNIQUE, NOT NULL, CHECK, and DEFAULT constraints:
/*
CREATE TABLE IF NOT EXISTS ratings_reference (
    rating_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    book_id BIGINT NOT NULL,
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT NOT NULL,
    is_approved BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_ref_rating_user_book UNIQUE (user_id, book_id),
    CONSTRAINT fk_ref_rating_user FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT fk_ref_rating_book FOREIGN KEY (book_id) REFERENCES books(book_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
*/

-- A. Basic DML & Transaction Demonstration (safe reversible demo block)
BEGIN TRANSACTION;

INSERT INTO categories (category_name, slug, description)
VALUES ('DBMS Academic Demo', 'dbms-academic-demo', 'Temporary category for SQL DML verification');

UPDATE categories
SET description = 'Updated temporary category description'
WHERE slug = 'dbms-academic-demo';

SELECT category_id, category_name, slug, description
FROM categories
WHERE slug = 'dbms-academic-demo';

DELETE FROM categories
WHERE slug = 'dbms-academic-demo';

ROLLBACK;
