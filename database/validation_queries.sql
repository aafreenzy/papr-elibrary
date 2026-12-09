-- ============================================================================
-- Stage 22: 26 Executable DBMS SQL Validation Queries + EXPLAIN Plans
-- Demonstrates: Basic SELECT, WHERE, Joins (INNER, LEFT, RIGHT, SELF, Multi-Table),
-- Subqueries (Scalar, Correlated, IN, EXISTS, NOT EXISTS), Aggregates (COUNT, SUM,
-- AVG, MIN, MAX, GROUP BY, HAVING), Views, and EXPLAIN QUERY PLAN.
-- ============================================================================

-- Q01: Retrieve all books
SELECT book_id, title, isbn, language, publication_year, source
FROM books
ORDER BY book_id;

-- Q02: Find books by title
SELECT book_id, title, publication_year
FROM books
WHERE title LIKE '%Database%';

-- Q03: Find books by author (Multi-table INNER JOIN)
SELECT b.book_id, b.title, a.author_name
FROM books b
INNER JOIN book_authors ba ON b.book_id = ba.book_id
INNER JOIN authors a ON ba.author_id = a.author_id
WHERE a.author_name LIKE '%Martin%';

-- Q04: Retrieve books by category (Multi-table INNER JOIN)
SELECT b.book_id, b.title, c.category_name
FROM books b
INNER JOIN book_categories bc ON b.book_id = bc.book_id
INNER JOIN categories c ON bc.category_id = c.category_id
WHERE c.category_name = 'Databases';

-- Q05: Find books published after a specified year
SELECT book_id, title, publication_year
FROM books
WHERE publication_year > 2015
ORDER BY publication_year DESC;

-- Q06: Find books with an average rating above 4 (GROUP BY + HAVING)
SELECT b.book_id, b.title, ROUND(AVG(r.rating), 2) AS avg_rating, COUNT(r.rating_id) AS total_ratings
FROM books b
INNER JOIN ratings r ON b.book_id = r.book_id
WHERE r.is_approved = 1
GROUP BY b.book_id, b.title
HAVING AVG(r.rating) > 4.0
ORDER BY avg_rating DESC;

-- Q07: Display users and their ratings (INNER JOIN)
SELECT u.username, b.title, r.rating, r.review_text
FROM ratings r
INNER JOIN users u ON r.user_id = u.user_id
INNER JOIN books b ON r.book_id = b.book_id
ORDER BY r.created_at DESC;

-- Q08: Display books and their authors (LEFT JOIN)
SELECT b.book_id, b.title, COALESCE(a.author_name, 'Unassigned') AS author_name
FROM books b
LEFT JOIN book_authors ba ON b.book_id = ba.book_id
LEFT JOIN authors a ON ba.author_id = a.author_id
ORDER BY b.title, ba.author_order;

-- Q09: Retrieve users who have not rated any books (NOT EXISTS subquery)
SELECT u.user_id, u.username, u.role
FROM users u
WHERE NOT EXISTS (
    SELECT 1 FROM ratings r WHERE r.user_id = u.user_id
);

-- Q10: Retrieve books that have never been rated (LEFT JOIN + IS NULL)
SELECT b.book_id, b.title
FROM books b
LEFT JOIN ratings r ON b.book_id = r.book_id
WHERE r.rating_id IS NULL;

-- Q11: Find the most popular books (using rating count + reader count)
SELECT
    b.book_id,
    b.title,
    COUNT(DISTINCT r.rating_id) AS rating_count,
    COUNT(DISTINCT rh.history_id) AS reader_count
FROM books b
LEFT JOIN ratings r ON b.book_id = r.book_id
LEFT JOIN reading_history rh ON b.book_id = rh.book_id
GROUP BY b.book_id, b.title
ORDER BY rating_count DESC, reader_count DESC, b.title ASC
LIMIT 10;

-- Q12: Calculate average ratings by genre/category (AVG, MIN, MAX, COUNT)
SELECT
    c.category_name,
    COUNT(r.rating_id) AS review_count,
    ROUND(AVG(r.rating), 2) AS avg_rating,
    MIN(r.rating) AS min_rating,
    MAX(r.rating) AS max_rating
FROM categories c
INNER JOIN book_categories bc ON c.category_id = bc.category_id
INNER JOIN ratings r ON bc.book_id = r.book_id
GROUP BY c.category_id, c.category_name
ORDER BY avg_rating DESC;

-- Q13: Count books per category (RIGHT JOIN demonstration)
SELECT
    c.category_name,
    COUNT(bc.book_id) AS book_count
FROM book_categories bc
RIGHT JOIN categories c ON bc.category_id = c.category_id
GROUP BY c.category_id, c.category_name
ORDER BY book_count DESC;

-- Q14: Retrieve the most active readers (DISTINCT COUNT + SUM over pre-aggregated subquery)
SELECT
    u.username,
    COUNT(DISTINCT rh.book_id) AS books_tracked,
    COUNT(DISTINCT CASE WHEN rh.status = 'completed' THEN rh.history_id END) AS completed_books,
    COUNT(DISTINCT r.rating_id) AS ratings_submitted,
    COALESCE((SELECT SUM(rh2.progress_percentage) FROM reading_history rh2 WHERE rh2.user_id = u.user_id), 0) AS total_progress_points
FROM users u
LEFT JOIN reading_history rh ON u.user_id = rh.user_id
LEFT JOIN ratings r ON u.user_id = r.user_id
GROUP BY u.user_id, u.username
ORDER BY completed_books DESC, ratings_submitted DESC;

-- Q15: Find users who completed a particular book (IN subquery)
SELECT u.user_id, u.username
FROM users u
WHERE u.user_id IN (
    SELECT rh.user_id
    FROM reading_history rh
    INNER JOIN books b ON rh.book_id = b.book_id
    WHERE b.title = 'Database System Concepts' AND rh.status = 'completed'
);

-- Q16: Retrieve books saved by a particular user ('alice')
SELECT rl.list_name, b.book_id, b.title, rli.added_at
FROM reading_lists rl
INNER JOIN reading_list_items rli ON rl.list_id = rli.list_id
INNER JOIN books b ON rli.book_id = b.book_id
INNER JOIN users u ON rl.user_id = u.user_id
WHERE u.username = 'alice'
ORDER BY rli.added_at DESC;

-- Q17: Find common reading interests shared across users (SELF JOIN on user_interests)
SELECT
    u1.username AS user_one,
    u2.username AS user_two,
    c.category_name AS shared_interest
FROM user_interests ui1
INNER JOIN user_interests ui2
    ON ui1.category_id = ui2.category_id AND ui1.user_id < ui2.user_id
INNER JOIN users u1 ON ui1.user_id = u1.user_id
INNER JOIN users u2 ON ui2.user_id = u2.user_id
INNER JOIN categories c ON ui1.category_id = c.category_id
ORDER BY shared_interest, user_one;

-- Q18: Retrieve top-rated books using database view v_book_summary
SELECT book_id, title, avg_rating, rating_count
FROM v_book_summary
WHERE rating_count > 0
ORDER BY avg_rating DESC, rating_count DESC
LIMIT 5;

-- Q19: Calculate total completed books per user
SELECT
    u.username,
    COUNT(rh.history_id) AS total_completed
FROM users u
LEFT JOIN reading_history rh
    ON u.user_id = rh.user_id AND rh.status = 'completed'
GROUP BY u.user_id, u.username
ORDER BY total_completed DESC;

-- Q20: Find the most frequently reviewed authors
SELECT
    a.author_name,
    COUNT(r.rating_id) AS total_reviews,
    ROUND(AVG(r.rating), 2) AS avg_author_rating
FROM authors a
INNER JOIN book_authors ba ON a.author_id = ba.author_id
INNER JOIN ratings r ON ba.book_id = r.book_id
GROUP BY a.author_id, a.author_name
ORDER BY total_reviews DESC, avg_author_rating DESC;

-- Q21: Find books with no PDF but a valid external reading link
SELECT book_id, title, external_reading_url
FROM books
WHERE (pdf_file IS NULL OR pdf_file = '')
  AND external_reading_url != '';

-- Q22: Retrieve recently imported books (from API or seed log)
SELECT
    ail.import_id,
    ail.provider,
    ail.external_identifier,
    ail.status,
    b.title,
    ail.imported_at
FROM api_import_logs ail
LEFT JOIN books b ON ail.book_id = b.book_id
ORDER BY ail.imported_at DESC
LIMIT 10;

-- Q23: Find duplicate ISBN values (data quality validation query)
SELECT isbn, COUNT(*) AS duplicate_count
FROM books
WHERE isbn IS NOT NULL AND isbn != ''
GROUP BY isbn
HAVING COUNT(*) > 1;

-- Q24: Find users with similar reading patterns (SELF JOIN on high ratings >= 4)
SELECT
    u1.username AS reader_a,
    u2.username AS reader_b,
    COUNT(*) AS shared_high_rated_books
FROM ratings r1
INNER JOIN ratings r2
    ON r1.book_id = r2.book_id
   AND r1.user_id < r2.user_id
   AND r1.rating >= 4
   AND r2.rating >= 4
INNER JOIN users u1 ON r1.user_id = u1.user_id
INNER JOIN users u2 ON r2.user_id = u2.user_id
GROUP BY u1.user_id, u1.username, u2.user_id, u2.username
ORDER BY shared_high_rated_books DESC;

-- Q25: Generate recommendation candidate list for 'alice' (Correlated NOT EXISTS + Scalar Subquery)
SELECT
    b.book_id,
    b.title,
    COALESCE((SELECT ROUND(AVG(r.rating), 2) FROM ratings r WHERE r.book_id = b.book_id), 0) AS global_avg_rating
FROM books b
WHERE b.is_available = 1
  AND NOT EXISTS (
      SELECT 1
      FROM ratings r
      INNER JOIN users u ON r.user_id = u.user_id
      WHERE u.username = 'alice' AND r.book_id = b.book_id
  )
  AND NOT EXISTS (
      SELECT 1
      FROM reading_history rh
      INNER JOIN users u ON rh.user_id = u.user_id
      WHERE u.username = 'alice' AND rh.book_id = b.book_id AND rh.status = 'completed'
  )
ORDER BY global_avg_rating DESC, b.title ASC;

-- Q26: Query Optimization Analysis using EXPLAIN QUERY PLAN
EXPLAIN QUERY PLAN
SELECT b.book_id, b.title, AVG(r.rating)
FROM books b
LEFT JOIN ratings r ON b.book_id = r.book_id AND r.is_approved = 1
WHERE b.is_available = 1 AND b.language = 'English'
GROUP BY b.book_id, b.title;
