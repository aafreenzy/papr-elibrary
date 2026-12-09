# Installation, Configuration, and Database Backup Guide

## 1. Prerequisites
- **Python 3.11** (verified with `Python 3.11.5`)
- **Git** (optional for version control)
- **Database:** SQLite 3 (bundled with Python, active default) or **MySQL Server 8.x** (optional when `DB_ENGINE=mysql`)

---

## 2. Step-by-Step Setup

1. **Navigate to the project root:**
   ```powershell
   cd C:\Users\Aafre\.gemini\antigravity\scratch\digital_library
   ```

2. **Create and activate the Python 3.11 virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(If multiple Python versions are installed, invoke Python 3.11 explicitly when creating `.venv`.)*

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` and set a strong `DJANGO_SECRET_KEY`:
   ```powershell
   copy .env.example .env
   ```
   - Default active database in `.env`: `DB_ENGINE=sqlite3` (uses `db.sqlite3` with `PRAGMA foreign_keys = ON`).
   - To use MySQL 8.x instead, set `DB_ENGINE=mysql`, `DB_NAME=digital_library_db`, `DB_USER`, `DB_PASSWORD`, `DB_HOST=127.0.0.1`, `DB_PORT=3306` after creating `digital_library_db` (`CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`).

5. **Run database migrations:**
   ```powershell
   python manage.py migrate
   ```

6. **Load repeatable sample data (optional for demo/evaluation):**
   ```powershell
   python manage.py seed_data
   ```
   *(Demo accounts created by `seed_data` use `SEED_DEMO_PASSWORD` or default `LibraryDemo@2026` — for local demo use only.)*

7. **Create your own Administrator account:**
   ```powershell
   python manage.py createsuperuser
   ```

8. **Start the development server:**
   ```powershell
   python manage.py runserver
   ```
   Visit `http://127.0.0.1:8000/`.

---

## 3. Running Verification Commands
- **Full automated test suite (44 tests):**
  ```powershell
  python manage.py test tests -v 2
  ```
- **DBMS SQL views, triggers, indexes, and 26 validation queries:**
  ```powershell
  python manage.py run_sql_validation
  ```
- **Offline recommendation evaluation:**
  ```powershell
  python manage.py evaluate_recommendations --k 5
  ```
- **Django system & deployment check:**
  ```powershell
  python manage.py check
  python manage.py check --deploy
  ```

---

## 4. Database Backup & Restore
- **SQLite Backup:**
  ```powershell
  copy db.sqlite3 backups\db_backup_%DATE%.sqlite3
  ```
- **SQLite Restore:**
  Stop the server and copy the backup file back to `db.sqlite3`.
- **Django Portable Fixture Export / Restore:**
  ```powershell
  python manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission --indent 2 > backup.json
  python manage.py loaddata backup.json
  ```
