# Stage 22: DBMS SQL Implementation & Executed Query Documentation

**Active Database Verified:** SQLite `3.42.0` (`PRAGMA foreign_keys = ON`) — with MySQL 8.x (`InnoDB`, `utf8mb4`) compatibility maintained in `config/settings.py` and `database/procedures_mysql_reference.sql`.  
**Execution Command:** `python manage.py run_sql_validation`

---

## 1. Advanced DBMS Objects Applied & Verified

| Object Type | Name | Purpose | Verification Result |
|---|---|---|---|
| View | `v_book_summary` | Aggregates approved ratings and reader counts dynamically without denormalized columns | Created & queried (`Q18`) |
| View | `v_user_reading_activity` | Summarizes per-user ratings, completed books, active reads, and reading lists | Created & verified |
| View | `v_category_metrics` | Aggregates book count and average rating per category | Created & verified |
| Trigger | `trg_reading_history_auto_complete` | Sets `status='completed'` and `completed_at` when SQL `UPDATE` sets `progress_percentage=100` | Tested in `BEGIN...ROLLBACK`; `status=completed` verified |
| Trigger | `trg_reading_history_set_started` | Populates `started_at` when `status` changes to `currently_reading`/`completed` via SQL | Created & verified |
| Index | `idx_sql_ratings_book_approved_val` | Composite covering index on `ratings(book_id, is_approved, rating)` | Used as `COVERING INDEX` in `Q26 EXPLAIN QUERY PLAN` |
| Index | `idx_sql_history_user_accessed` | Composite index on `reading_history(user_id, last_accessed)` | Created & verified |
| Index | `idx_sql_books_avail_lang_year` | Composite index on `books(is_available, language, publication_year)` | Created & verified |
| Transaction | `BEGIN ... ROLLBACK` (`schema_documentation.sql`) | Demonstrates ACID rollback reversing temporary `INSERT` + `UPDATE` + `DELETE` | Verified 0 leftover rows |
| Stored Procedures | `database/procedures_mysql_reference.sql` | MySQL 8.x `sp_get_user_recommendation_candidates` & `sp_upsert_reading_progress` | Documented for MySQL target (SQLite lacks `CREATE PROCEDURE`) |

---

## 2. Executed Validation Queries (Q01–Q26)

All 26 queries below are stored in `database/validation_queries.sql` and were executed directly against the seeded database via `python manage.py run_sql_validation`.

### Q01 — Retrieve all books
- **Objective:** Verify full catalogue retrieval from `books`.
- **SQL:** `SELECT book_id, title, isbn, language, publication_year, source FROM books ORDER BY book_id;`
- **Expected:** All seeded books returned in ID order.
- **Actual:** `18 row(s)` — e.g. `(1, 'Database System Concepts', '9780078022159', 'English', 2019, 'manual')`.
- **Explanation:** Basic `SELECT` projection ordered by primary key.

### Q02 — Find books by title
- **Objective:** Pattern-match books by title substring.
- **SQL:** `SELECT book_id, title, publication_year FROM books WHERE title LIKE '%Database%';`
- **Expected:** Books containing "Database" in title.
- **Actual:** `1 row(s)` — `(1, 'Database System Concepts', 2019)`.
- **Explanation:** `LIKE` predicate filtering on indexed `title`.

### Q03 — Find books by author (Multi-table INNER JOIN)
- **Objective:** Resolve M:N authorship across `books`, `book_authors`, and `authors`.
- **SQL:** `SELECT b.book_id, b.title, a.author_name FROM books b INNER JOIN book_authors ba ON b.book_id = ba.book_id INNER JOIN authors a ON ba.author_id = a.author_id WHERE a.author_name LIKE '%Martin%';`
- **Expected:** Books authored by Martin Kleppmann / Robert C. Martin.
- **Actual:** `2 row(s)` — `Designing Data-Intensive Applications` (`Martin Kleppmann`), `Clean Code` (`Robert C. Martin`).
- **Explanation:** Demonstrates normalized M:N junction traversal via `INNER JOIN`.

### Q04 — Retrieve books by category
- **Objective:** Filter books belonging to `'Databases'`.
- **SQL:** `SELECT b.book_id, b.title, c.category_name FROM books b INNER JOIN book_categories bc ON b.book_id = bc.book_id INNER JOIN categories c ON bc.category_id = c.category_id WHERE c.category_name = 'Databases';`
- **Expected:** All books linked to Databases category.
- **Actual:** `4 row(s)` — including `Database System Concepts`, `Designing Data-Intensive Applications`.
- **Explanation:** Multi-table join through `book_categories`.

### Q05 — Find books published after 2015
- **Objective:** Range query on `publication_year`.
- **SQL:** `SELECT book_id, title, publication_year FROM books WHERE publication_year > 2015 ORDER BY publication_year DESC;`
- **Expected:** Modern books post-2015.
- **Actual:** `9 row(s)` — top rows from `2022` (`Django for Professionals`, `Hands-On Machine Learning with Scikit-Learn`).
- **Explanation:** Range filter leveraging `publication_year` index.

### Q06 — Find books with average rating above 4 (`GROUP BY` + `HAVING`)
- **Objective:** Identify high-rated titles via post-aggregation filtering.
- **SQL:** `SELECT b.book_id, b.title, ROUND(AVG(r.rating), 2) AS avg_rating, COUNT(r.rating_id) AS total_ratings FROM books b INNER JOIN ratings r ON b.book_id = r.book_id WHERE r.is_approved = 1 GROUP BY b.book_id, b.title HAVING AVG(r.rating) > 4.0 ORDER BY avg_rating DESC;`
- **Expected:** Only books whose approved `AVG(rating) > 4.0`.
- **Actual:** `9 row(s)` — e.g. `(1, 'Database System Concepts', 5.0, 2)`.
- **Explanation:** `WHERE` filters rows before grouping; `HAVING` filters groups after `AVG()`.

### Q07 — Display users and their ratings
- **Objective:** Join `ratings`, `users`, and `books`.
- **SQL:** `SELECT u.username, b.title, r.rating, r.review_text FROM ratings r INNER JOIN users u ON r.user_id = u.user_id INNER JOIN books b ON r.book_id = b.book_id ORDER BY r.created_at DESC;`
- **Expected:** All 18 seeded ratings with usernames and titles.
- **Actual:** `18 row(s)`.
- **Explanation:** Standard 3-table inner join.

### Q08 — Display books and their authors (`LEFT JOIN`)
- **Objective:** Preserve books even if no author is assigned.
- **SQL:** `SELECT b.book_id, b.title, COALESCE(a.author_name, 'Unassigned') AS author_name FROM books b LEFT JOIN book_authors ba ON b.book_id = ba.book_id LEFT JOIN authors a ON ba.author_id = a.author_id ORDER BY b.title, ba.author_order;`
- **Expected:** All book-author pairs (including multi-author books).
- **Actual:** `24 row(s)`.
- **Explanation:** `LEFT JOIN` + `COALESCE` avoids dropping books with zero authors.

### Q09 — Users who have not rated any books (`NOT EXISTS`)
- **Objective:** Anti-join via correlated `NOT EXISTS`.
- **SQL:** `SELECT u.user_id, u.username, u.role FROM users u WHERE NOT EXISTS (SELECT 1 FROM ratings r WHERE r.user_id = u.user_id);`
- **Expected:** Admin user (seeded without ratings).
- **Actual:** `1 row(s)` — `(1, 'admin', 'admin')`.
- **Explanation:** Correlated `NOT EXISTS` short-circuits on first match.

### Q10 — Books never rated (`LEFT JOIN ... IS NULL`)
- **Objective:** Identify unrated catalogue items.
- **SQL:** `SELECT b.book_id, b.title FROM books b LEFT JOIN ratings r ON b.book_id = r.book_id WHERE r.rating_id IS NULL;`
- **Expected:** Books with zero rows in `ratings`.
- **Actual:** `5 row(s)` — e.g. `A Brief History of Time`, `Introduction to Algorithms`.
- **Explanation:** Left outer anti-join pattern.

### Q11 — Most popular books
- **Objective:** Rank books by distinct ratings and distinct readers.
- **SQL:** `SELECT b.book_id, b.title, COUNT(DISTINCT r.rating_id) AS rating_count, COUNT(DISTINCT rh.history_id) AS reader_count FROM books b LEFT JOIN ratings r ON b.book_id = r.book_id LEFT JOIN reading_history rh ON b.book_id = rh.book_id GROUP BY b.book_id, b.title ORDER BY rating_count DESC, reader_count DESC, b.title ASC LIMIT 10;`
- **Expected:** Top 10 books by engagement.
- **Actual:** `10 row(s)` — `(2, 'Designing Data-Intensive Applications', 3, 3)` leads.
- **Explanation:** `COUNT(DISTINCT ...)` prevents multi-join row multiplication.

### Q12 — Average ratings by category (`AVG`, `MIN`, `MAX`, `COUNT`)
- **Objective:** Compute rating statistics per genre.
- **SQL:** `SELECT c.category_name, COUNT(r.rating_id) AS review_count, ROUND(AVG(r.rating), 2) AS avg_rating, MIN(r.rating) AS min_rating, MAX(r.rating) AS max_rating FROM categories c INNER JOIN book_categories bc ON c.category_id = bc.category_id INNER JOIN ratings r ON bc.book_id = r.book_id GROUP BY c.category_id, c.category_name ORDER BY avg_rating DESC;`
- **Expected:** Aggregate summary per rated category.
- **Actual:** `8 row(s)` — `('Computer Science', 4, 4.75, 4, 5)`, `('Databases', 7, 4.71, 4, 5)`.
- **Explanation:** Demonstrates four aggregate functions together.

### Q13 — Count books per category (`RIGHT JOIN`)
- **Objective:** Include all categories even if 0 books exist.
- **SQL:** `SELECT c.category_name, COUNT(bc.book_id) AS book_count FROM book_categories bc RIGHT JOIN categories c ON bc.category_id = c.category_id GROUP BY c.category_id, c.category_name ORDER BY book_count DESC;`
- **Expected:** All 8 categories with counts.
- **Actual:** `8 row(s)` — `('Software Engineering', 6)`, `('Computer Science', 4)`.
- **Explanation:** Explicit `RIGHT JOIN` preserving the right-hand `categories` table.

### Q14 — Most active readers
- **Objective:** Count tracked books, completed books, submitted ratings, and summed progress points per user.
- **SQL:** `SELECT u.username, COUNT(DISTINCT rh.book_id) AS books_tracked, COUNT(DISTINCT CASE WHEN rh.status = 'completed' THEN rh.history_id END) AS completed_books, COUNT(DISTINCT r.rating_id) AS ratings_submitted, COALESCE((SELECT SUM(rh2.progress_percentage) FROM reading_history rh2 WHERE rh2.user_id = u.user_id), 0) AS total_progress_points FROM users u LEFT JOIN reading_history rh ON u.user_id = rh.user_id LEFT JOIN ratings r ON u.user_id = r.user_id GROUP BY u.user_id, u.username ORDER BY completed_books DESC, ratings_submitted DESC;`
- **Expected:** Accurate counts without join-fanout distortion.
- **Actual:** `6 row(s)` — `('alice', 4, 4, 4, 400)`.
- **Explanation:** Uses `COUNT(DISTINCT ...)` and a scalar subquery for `SUM` to avoid double-counting across two 1:N joins.

### Q15 — Users who completed a particular book (`IN` subquery)
- **Objective:** Find readers who finished `'Database System Concepts'`.
- **SQL:** `SELECT u.user_id, u.username FROM users u WHERE u.user_id IN (SELECT rh.user_id FROM reading_history rh INNER JOIN books b ON rh.book_id = b.book_id WHERE b.title = 'Database System Concepts' AND rh.status = 'completed');`
- **Expected:** Users with `completed` status for that title.
- **Actual:** `3 row(s)` (including `alice`, `bob`).
- **Explanation:** `IN` membership subquery.

### Q16 — Books saved by a particular user (`'alice'`)
- **Objective:** Inspect personal reading list items for `'alice'`.
- **SQL:** `SELECT rl.list_name, b.book_id, b.title, rli.added_at FROM reading_lists rl INNER JOIN reading_list_items rli ON rl.list_id = rli.list_id INNER JOIN books b ON rli.book_id = b.book_id INNER JOIN users u ON rl.user_id = u.user_id WHERE u.username = 'alice' ORDER BY rli.added_at DESC;`
- **Expected:** Books saved in Alice's lists.
- **Actual:** `2 row(s)` (`Designing Data-Intensive Applications`, `Database System Concepts`).
- **Explanation:** 4-table join filtering by username.

### Q17 — Common reading interests (`SELF JOIN` on `user_interests`)
- **Objective:** Find pairs of distinct users sharing category preferences.
- **SQL:** `SELECT u1.username AS user_one, u2.username AS user_two, c.category_name AS shared_interest FROM user_interests ui1 INNER JOIN user_interests ui2 ON ui1.category_id = ui2.category_id AND ui1.user_id < ui2.user_id INNER JOIN users u1 ON ui1.user_id = u1.user_id INNER JOIN users u2 ON ui2.user_id = u2.user_id INNER JOIN categories c ON ui1.category_id = c.category_id ORDER BY shared_interest, user_one;`
- **Expected:** Ordered unique user pairs per shared category.
- **Actual:** `6 row(s)` — e.g. `('bob', 'charlie', 'Artificial Intelligence')`.
- **Explanation:** `ui1.user_id < ui2.user_id` eliminates self-pairs and symmetric duplicates.

### Q18 — Top-rated books from database view `v_book_summary`
- **Objective:** Query reusable database view.
- **SQL:** `SELECT book_id, title, avg_rating, rating_count FROM v_book_summary WHERE rating_count > 0 ORDER BY avg_rating DESC, rating_count DESC LIMIT 5;`
- **Expected:** Top 5 rated titles.
- **Actual:** `5 row(s)` — `(1, 'Database System Concepts', 5.0, 2)` at #1.
- **Explanation:** Demonstrates abstraction and reuse via SQL `VIEW`.

### Q19 — Total completed books per user
- **Objective:** Count completions including users with 0 completions.
- **SQL:** `SELECT u.username, COUNT(rh.history_id) AS total_completed FROM users u LEFT JOIN reading_history rh ON u.user_id = rh.user_id AND rh.status = 'completed' GROUP BY u.user_id, u.username ORDER BY total_completed DESC;`
- **Expected:** All 6 users with completion counts.
- **Actual:** `6 row(s)` — `('alice', 4)`, `('bob', 4)`.
- **Explanation:** Placing `rh.status = 'completed'` inside `ON` preserves zero-count users.

### Q20 — Most frequently reviewed authors
- **Objective:** Rank authors by total reviews across their books.
- **SQL:** `SELECT a.author_name, COUNT(r.rating_id) AS total_reviews, ROUND(AVG(r.rating), 2) AS avg_author_rating FROM authors a INNER JOIN book_authors ba ON a.author_id = ba.author_id INNER JOIN ratings r ON ba.book_id = r.book_id GROUP BY a.author_id, a.author_name ORDER BY total_reviews DESC, avg_author_rating DESC;`
- **Expected:** Authors ranked by review volume.
- **Actual:** `16 row(s)` — `('Martin Kleppmann', 3, 4.67)`.
- **Explanation:** Aggregates across author → book → rating relationship.

### Q21 — Books with no PDF but a valid external reading link
- **Objective:** Audit digital accessibility sources.
- **SQL:** `SELECT book_id, title, external_reading_url FROM books WHERE (pdf_file IS NULL OR pdf_file = '') AND external_reading_url != '';`
- **Expected:** Seeded external-link books without uploaded PDFs.
- **Actual:** `18 row(s)`.
- **Explanation:** NULL-safe string condition check.

### Q22 — Recently imported books (`api_import_logs`)
- **Objective:** Inspect external API import audit log.
- **SQL:** `SELECT ail.import_id, ail.provider, ail.external_identifier, ail.status, b.title, ail.imported_at FROM api_import_logs ail LEFT JOIN books b ON ail.book_id = b.book_id ORDER BY ail.imported_at DESC LIMIT 10;`
- **Expected:** Latest import log entries (0 before live API imports, populated whenever API import runs).
- **Actual:** `0 row(s)` on clean seed DB (tested separately with mocked Open Library imports in `tests.test_books`).
- **Explanation:** `LEFT JOIN` retains failed/duplicate logs where `book_id` may be `NULL`.

### Q23 — Duplicate ISBN audit query
- **Objective:** Verify data quality invariant (no duplicate non-null ISBNs).
- **SQL:** `SELECT isbn, COUNT(*) AS duplicate_count FROM books WHERE isbn IS NOT NULL AND isbn != '' GROUP BY isbn HAVING COUNT(*) > 1;`
- **Expected:** `0 row(s)` due to `UNIQUE` constraint.
- **Actual:** `0 row(s)`.
- **Explanation:** Confirms uniqueness integrity across the catalogue.

### Q24 — Users with similar reading patterns (`SELF JOIN` on `ratings >= 4`)
- **Objective:** Discover collaborative peer overlaps directly in SQL.
- **SQL:** `SELECT u1.username AS reader_a, u2.username AS reader_b, COUNT(*) AS shared_high_rated_books FROM ratings r1 INNER JOIN ratings r2 ON r1.book_id = r2.book_id AND r1.user_id < r2.user_id AND r1.rating >= 4 AND r2.rating >= 4 INNER JOIN users u1 ON r1.user_id = u1.user_id INNER JOIN users u2 ON r2.user_id = u2.user_id GROUP BY u1.user_id, u1.username, u2.user_id, u2.username ORDER BY shared_high_rated_books DESC;`
- **Expected:** Peer pairs sharing high-rated books.
- **Actual:** `4 row(s)` — `('alice', 'bob', 2)`, `('alice', 'evan', 2)`.
- **Explanation:** SQL-level foundation of user-based collaborative filtering.

### Q25 — Recommendation candidate list for `'alice'`
- **Objective:** Exclude rated and completed books using correlated `NOT EXISTS` + scalar rating subquery.
- **SQL:** `SELECT b.book_id, b.title, COALESCE((SELECT ROUND(AVG(r.rating), 2) FROM ratings r WHERE r.book_id = b.book_id), 0) AS global_avg_rating FROM books b WHERE b.is_available = 1 AND NOT EXISTS (SELECT 1 FROM ratings r INNER JOIN users u ON r.user_id = u.user_id WHERE u.username = 'alice' AND r.book_id = b.book_id) AND NOT EXISTS (SELECT 1 FROM reading_history rh INNER JOIN users u ON rh.user_id = u.user_id WHERE u.username = 'alice' AND rh.book_id = b.book_id AND rh.status = 'completed') ORDER BY global_avg_rating DESC, b.title ASC;`
- **Expected:** Unseen candidate books for `'alice'`.
- **Actual:** `14 row(s)` — e.g. `Django for Professionals` (5.0), `Introduction to Probability` (5.0).
- **Explanation:** Matches the candidate filtering stage of `HybridRecommender`.

### Q26 — Query Optimization Analysis (`EXPLAIN QUERY PLAN`)
- **Objective:** Verify index utilization on catalogue rating aggregation query.
- **SQL:** `EXPLAIN QUERY PLAN SELECT b.book_id, b.title, AVG(r.rating) FROM books b LEFT JOIN ratings r ON b.book_id = r.book_id AND r.is_approved = 1 WHERE b.is_available = 1 AND b.language = 'English' GROUP BY b.book_id, b.title;`
- **Actual Plan Output:**
  1. `SEARCH b USING INDEX books_is_available_db888aa4 (is_available=?)`
  2. `SEARCH r USING COVERING INDEX idx_sql_ratings_book_approved_val (book_id=? AND is_approved=?) LEFT-JOIN`
- **Explanation:** Confirms both tables avoid full table scans and `ratings` is served directly from the composite covering index `idx_sql_ratings_book_approved_val`.
