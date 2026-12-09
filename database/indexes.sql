-- ============================================================================
-- Stage 22: Targeted Indexes & Query Plan Analysis
-- ============================================================================

-- Composite index supporting approved book rating aggregations
CREATE INDEX IF NOT EXISTS idx_sql_ratings_book_approved_val
ON ratings (book_id, is_approved, rating);

-- Composite index supporting recent user reading history queries
CREATE INDEX IF NOT EXISTS idx_sql_history_user_accessed
ON reading_history (user_id, last_accessed);

-- Composite index supporting available book filtering by language & year
CREATE INDEX IF NOT EXISTS idx_sql_books_avail_lang_year
ON books (is_available, language, publication_year);
