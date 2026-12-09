-- ============================================================================
-- Stage 22: Meaningful Database Triggers (SQLite Syntax; MySQL Equivalent Noted)
-- Purpose: Guarantee domain state invariants even when direct SQL updates
-- bypass Django ORM save() hooks.
-- ============================================================================

DROP TRIGGER IF EXISTS trg_reading_history_auto_complete;
CREATE TRIGGER trg_reading_history_auto_complete
AFTER UPDATE OF progress_percentage ON reading_history
FOR EACH ROW
WHEN NEW.progress_percentage = 100 AND NEW.status != 'completed'
BEGIN
    UPDATE reading_history
    SET status = 'completed',
        started_at = COALESCE(started_at, CURRENT_TIMESTAMP),
        completed_at = COALESCE(completed_at, CURRENT_TIMESTAMP),
        last_accessed = CURRENT_TIMESTAMP
    WHERE history_id = NEW.history_id;
END;

DROP TRIGGER IF EXISTS trg_reading_history_set_started;
CREATE TRIGGER trg_reading_history_set_started
AFTER UPDATE OF status ON reading_history
FOR EACH ROW
WHEN NEW.status IN ('currently_reading', 'completed') AND NEW.started_at IS NULL
BEGIN
    UPDATE reading_history
    SET started_at = CURRENT_TIMESTAMP,
        last_accessed = CURRENT_TIMESTAMP
    WHERE history_id = NEW.history_id;
END;
