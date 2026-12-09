-- ============================================================================
-- Stage 22: Stored Procedures Reference (MySQL 8.x Syntax)
-- Note: SQLite does not support CREATE PROCEDURE; these procedures document the
-- MySQL 8.x stored-routine design for academic evaluation when DB_ENGINE=mysql.
-- ============================================================================

/*
DELIMITER $$

CREATE PROCEDURE sp_get_user_recommendation_candidates(IN p_user_id BIGINT)
BEGIN
    SELECT
        b.book_id,
        b.title,
        b.language,
        ROUND(COALESCE(AVG(r.rating), 0), 2) AS avg_rating,
        COUNT(r.rating_id) AS rating_count
    FROM books b
    LEFT JOIN ratings r ON b.book_id = r.book_id AND r.is_approved = 1
    WHERE b.is_available = 1
      AND NOT EXISTS (
          SELECT 1 FROM ratings ur
          WHERE ur.user_id = p_user_id AND ur.book_id = b.book_id
      )
      AND NOT EXISTS (
          SELECT 1 FROM reading_history rh
          WHERE rh.user_id = p_user_id AND rh.book_id = b.book_id AND rh.status = 'completed'
      )
    GROUP BY b.book_id, b.title, b.language
    ORDER BY avg_rating DESC, rating_count DESC, b.title ASC;
END$$

CREATE PROCEDURE sp_upsert_reading_progress(
    IN p_user_id BIGINT,
    IN p_book_id BIGINT,
    IN p_status VARCHAR(25),
    IN p_progress SMALLINT
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;
    INSERT INTO reading_history (user_id, book_id, status, progress_percentage, started_at, completed_at, last_accessed)
    VALUES (
        p_user_id,
        p_book_id,
        p_status,
        p_progress,
        IF(p_status IN ('currently_reading', 'completed'), NOW(), NULL),
        IF(p_status = 'completed', NOW(), NULL),
        NOW()
    )
    ON DUPLICATE KEY UPDATE
        status = VALUES(status),
        progress_percentage = VALUES(progress_percentage),
        started_at = COALESCE(started_at, VALUES(started_at)),
        completed_at = IF(VALUES(status) = 'completed', COALESCE(completed_at, NOW()), NULL),
        last_accessed = NOW();
    COMMIT;
END$$

DELIMITER ;
*/
