"""
Executes Stage 22 SQL scripts (views, triggers, indexes, DML transaction demo,
and 26 validation queries) against the active database and prints actual results.
"""

import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = 'Applies database SQL views/triggers/indexes and executes all 26 validation queries.'

    def handle(self, *args, **options):
        db_dir = Path(settings.BASE_DIR) / 'database'

        with connection.cursor() as cursor:
            raw_conn = connection.connection
            for script_name in ('views.sql', 'triggers.sql', 'indexes.sql'):
                sql_text = (db_dir / script_name).read_text(encoding='utf-8')
                raw_conn.executescript(sql_text)
                self.stdout.write(self.style.SUCCESS(f'Executed {script_name} successfully.'))

            # Test DML + ROLLBACK script
            dml_sql = (db_dir / 'schema_documentation.sql').read_text(encoding='utf-8')
            raw_conn.executescript(dml_sql)
            cursor.execute("SELECT COUNT(*) FROM categories WHERE slug = 'dbms-academic-demo'")
            assert cursor.fetchone()[0] == 0, 'ROLLBACK did not reverse temporary category!'
            self.stdout.write(self.style.SUCCESS('Verified schema_documentation.sql DML + ROLLBACK.'))

            # Parse and execute Q01..Q26 individually
            val_sql = (db_dir / 'validation_queries.sql').read_text(encoding='utf-8')
            blocks = re.split(r'(?=--\s*Q\d+:)', val_sql)
            q_count = 0
            for block in blocks:
                block = block.strip()
                if not block.startswith('-- Q'):
                    continue
                lines = block.splitlines()
                header = lines[0].lstrip('- ').strip()
                stmt = '\n'.join(line for line in lines[1:] if not line.strip().startswith('--')).strip().rstrip(';')
                if not stmt:
                    continue
                cursor.execute(stmt)
                rows = cursor.fetchall()
                q_count += 1
                sample = rows[:2] if rows else []
                self.stdout.write(f'{header} -> {len(rows)} row(s) | sample: {sample}')

            # Verify trigger behavior inside an explicit BEGIN ... ROLLBACK transaction
            cursor.execute("BEGIN;")
            cursor.execute(
                """
                SELECT u.user_id, b.book_id
                FROM users u CROSS JOIN books b
                WHERE NOT EXISTS (
                    SELECT 1 FROM reading_history rh
                    WHERE rh.user_id = u.user_id AND rh.book_id = b.book_id
                )
                LIMIT 1
                """
            )
            pair = cursor.fetchone()
            assert pair is not None, 'No available (user, book) pair for trigger test.'
            uid, bid = pair
            cursor.execute(
                "INSERT INTO reading_history (user_id, book_id, status, progress_percentage, last_accessed) "
                "VALUES (%s, %s, 'currently_reading', 50, CURRENT_TIMESTAMP)",
                [uid, bid],
            )
            cursor.execute(
                "SELECT history_id FROM reading_history WHERE user_id=%s AND book_id=%s",
                [uid, bid],
            )
            hid = cursor.fetchone()[0]
            cursor.execute(
                "UPDATE reading_history SET progress_percentage = 100 WHERE history_id = %s",
                [hid],
            )
            cursor.execute(
                "SELECT status, completed_at FROM reading_history WHERE history_id = %s",
                [hid],
            )
            trig_status, trig_completed = cursor.fetchone()
            assert trig_status == 'completed' and trig_completed is not None
            cursor.execute("ROLLBACK;")
            self.stdout.write(self.style.SUCCESS(
                f'Verified trigger trg_reading_history_auto_complete (status={trig_status}) and rolled back test mutation.'
            ))

            self.stdout.write(self.style.SUCCESS(f'Total validation queries executed: {q_count}'))
