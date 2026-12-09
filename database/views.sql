-- ============================================================================
-- Stage 22: Database Views (Executable on SQLite 3.42+ and MySQL 8.x)
-- Purpose: Compute derived ratings and reading metrics dynamically without
-- introducing denormalized summary columns into core 3NF tables.
-- ============================================================================

DROP VIEW IF EXISTS v_book_summary;
CREATE VIEW v_book_summary AS
SELECT
    b.book_id,
    b.title,
    b.isbn,
    b.language,
    b.publication_year,
    b.source,
    b.is_available,
    ROUND(COALESCE(AVG(CASE WHEN r.is_approved = 1 THEN r.rating END), 0), 2) AS avg_rating,
    COUNT(DISTINCT CASE WHEN r.is_approved = 1 THEN r.rating_id END) AS rating_count,
    COUNT(DISTINCT rh.history_id) AS total_readers
FROM books b
LEFT JOIN ratings r ON b.book_id = r.book_id
LEFT JOIN reading_history rh ON b.book_id = rh.book_id
GROUP BY b.book_id, b.title, b.isbn, b.language, b.publication_year, b.source, b.is_available;

DROP VIEW IF EXISTS v_user_reading_activity;
CREATE VIEW v_user_reading_activity AS
SELECT
    u.user_id,
    u.username,
    u.role,
    COALESCE(up.full_name, u.username) AS full_name,
    COUNT(DISTINCT r.rating_id) AS total_ratings,
    ROUND(COALESCE(AVG(r.rating), 0), 2) AS avg_rating_given,
    COUNT(DISTINCT CASE WHEN rh.status = 'completed' THEN rh.history_id END) AS completed_books,
    COUNT(DISTINCT CASE WHEN rh.status = 'currently_reading' THEN rh.history_id END) AS active_books,
    COUNT(DISTINCT rl.list_id) AS total_reading_lists
FROM users u
LEFT JOIN user_profiles up ON u.user_id = up.user_id
LEFT JOIN ratings r ON u.user_id = r.user_id
LEFT JOIN reading_history rh ON u.user_id = rh.user_id
LEFT JOIN reading_lists rl ON u.user_id = rl.user_id
GROUP BY u.user_id, u.username, u.role, up.full_name;

DROP VIEW IF EXISTS v_category_metrics;
CREATE VIEW v_category_metrics AS
SELECT
    c.category_id,
    c.category_name,
    c.slug,
    COUNT(DISTINCT bc.book_id) AS book_count,
    ROUND(COALESCE(AVG(CASE WHEN r.is_approved = 1 THEN r.rating END), 0), 2) AS avg_category_rating,
    COUNT(DISTINCT r.rating_id) AS total_reviews
FROM categories c
LEFT JOIN book_categories bc ON c.category_id = bc.category_id
LEFT JOIN ratings r ON bc.book_id = r.book_id
GROUP BY c.category_id, c.category_name, c.slug;
