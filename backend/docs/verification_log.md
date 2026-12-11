# Stage Verification & Calibration Log

---

## Stage 1 — Requirements Analysis
- **Files Created:**
  - `docs/stage_tracker.md`
  - `docs/requirements.md`
- **Files Modified:** None
- **Features Implemented:** Complete SRS covering functional requirements (`FR-01`–`FR-19`), non-functional requirements (`NFR-01`–`NFR-06`), 3 user roles, 7 core use cases, system boundaries, assumptions/constraints, and traceability matrix.
- **Commands Executed:** Workspace inspection (`Get-ChildItem`, Python/MySQL/uv checks).
- **Database Changes:** None (planning stage).
- **Tests Executed:** Requirements traceability verification (confirmed every stated objective maps to ≥ 1 module, FR, and TC).
- **Test Results:** PASSED (19/19 functional requirements mapped).
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** MySQL credentials for Stage 3 connection not yet supplied/verified.
- **Stage Status:** **PASSED**

---

## Stage 2 — System Architecture
- **Files Created:**
  - `docs/architecture.md`
  - `requirements.txt`
  - `.env.example`
  - `docs/verification_log.md`
- **Files Modified:**
  - `docs/stage_tracker.md`
- **Features Implemented:** Modular 7-app Django architecture (`core`, `accounts`, `library`, `reading`, `reviews`, `recommendations`, `dashboard`), Mermaid system diagram, component responsibility boundaries, request/DB/API/ML workflows, dependency specification.
- **Commands Executed:** None required for static architecture documentation.
- **Database Changes:** None (planning stage).
- **Tests Executed:** Architectural boundary & workflow calibration check against strict stack requirements (Django 5.x, MySQL 8.x InnoDB `utf8mb4`, Bootstrap 5, Open Library API, Pandas/NumPy/Scikit-learn).
- **Test Results:** PASSED.
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** Implementation begins in Stage 3.
- **Stage Status:** **PASSED**

---

## Stage 3 — Environment Setup
- **Files Created:**
  - `.gitignore`, `.env`, `core/urls.py`, `templates/landing.html`
- **Files Modified:**
  - `config/settings.py`, `config/urls.py`, `core/apps.py`, `core/views.py`, `accounts/models.py`, `.env.example`, `docs/stage_tracker.md`
- **Features Implemented:** Python 3.11.5 `.venv` with 23 packages, Git repo initialized, Django project + 7 modular apps, environment-driven settings, SQLite 3.42.0 configured per explicit user approval (`"use sqlite no problem"`) after MySQL password prompt, `PRAGMA foreign_keys = ON` enforced via `connection_created` signal, health-check and landing endpoints.
- **Commands Executed:**
  - `uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt`
  - `.\.venv\Scripts\python.exe manage.py check`
  - `.\.venv\Scripts\python.exe manage.py makemigrations accounts`
  - `.\.venv\Scripts\python.exe manage.py migrate`
  - `runserver 127.0.0.1:8011` + live HTTP probe (`/` and `/health/`)
- **Database Changes:** Created `db.sqlite3`; applied 19 initial migrations (`contenttypes`, `auth`, `accounts`, `admin`, `sessions`).
- **Tests Executed:** System check, migration execution, `SELECT sqlite_version()`, `PRAGMA foreign_keys`, HTTP 200 verification on `/` and `/health/`.
- **Test Results:** PASSED (`System check identified no issues (0 silenced)`, `/` 200 OK, `/health/` 200 OK `{"status": "ok", "vendor": "sqlite", "version": "SQLite 3.42.0", "foreign_keys_enabled": true}`).
- **Known Errors:** Local MySQL `root@localhost` required credentials not present in environment; resolved via user-approved switch to SQLite (`DB_ENGINE=sqlite3`), while retaining MySQL compatibility in `settings.py`.
- **Fixes Applied:** Added `DB_ENGINE` switch in `config/settings.py` and `connection_created` `PRAGMA foreign_keys = ON` hook in `core/apps.py`.
- **Remaining Limitations:** MySQL server execution skipped unless credentials are supplied later in `.env`.
- **Stage Status:** **PASSED**

---

## Stage 4 — ER Diagram and Database Design
- **Files Created:**
  - `docs/er_diagram.md`
  - `docs/schema.md`
- **Files Modified:**
  - `docs/stage_tracker.md`
- **Features Implemented:** Complete conceptual/logical ER diagram (14 entities), cardinality & deletion-policy table, relational schema notation, functional dependencies, and 1NF/2NF/3NF normalization proofs.
- **Commands Executed:** None (design stage).
- **Database Changes:** None (schema design validated before Stage 5 DDL generation).
- **Tests Executed:** Design checklist verification against required cardinalities (user→multiple ratings, book↔multiple authors, user→multiple reading lists, book↔multiple categories).
- **Test Results:** PASSED.
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stage 5 — Schema Implementation
- **Files Created:**
  - `library/migrations/0001_initial.py`, `accounts/migrations/0002_userprofile_userinterest.py`, `reading/migrations/0001_initial.py`, `recommendations/migrations/0001_initial.py`, `reviews/migrations/0001_initial.py`
  - `tests/__init__.py`, `tests/test_database.py`
- **Files Modified:**
  - `accounts/models.py`, `library/models.py`, `reading/models.py`, `reviews/models.py`, `recommendations/models.py`, `docs/stage_tracker.md`
- **Features Implemented:** All 14 normalized models with explicit PKs, FKs (`CASCADE` / `SET_NULL`), composite unique constraints, `CHECK` constraints (`rating` 1–5, `progress_percentage` 0–100, `preference_weight` 0–5, birth/publication years), targeted composite B-tree indexes, and `transaction.atomic()` verification.
- **Commands Executed:**
  - `.\.venv\Scripts\python.exe manage.py makemigrations`
  - `.\.venv\Scripts\python.exe manage.py migrate`
  - `.\.venv\Scripts\python.exe manage.py test tests.test_database -v 2`
- **Database Changes:** Created 14 domain tables + Django system tables with all constraints and indexes.
- **Tests Executed:** 8 database constraint & transaction tests in `tests/test_database.py` (`TestCase` + `TransactionTestCase`).
- **Test Results:** PASSED (`Ran 8 tests in 7.438s — OK`).
- **Known Errors:** Initial `TestCase` test for FK failed because Django SQLite FKs are `DEFERRABLE INITIALLY DEFERRED` and require `COMMIT` (`TransactionTestCase`) to trigger during the test block.
- **Fixes Applied:** Separated FK & rollback tests into `DatabaseTransactionAndFKTests(TransactionTestCase)` in `tests/test_database.py`.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stage 6 — Admin Panel and Initial Data
- **Files Created:**
  - `core/management/__init__.py`, `core/management/commands/__init__.py`, `core/management/commands/seed_data.py`, `tests/test_admin_seed.py`
- **Files Modified:**
  - `accounts/admin.py`, `library/admin.py`, `reading/admin.py`, `reviews/admin.py`, `recommendations/admin.py`, `docs/stage_tracker.md`
- **Features Implemented:** Registered all 14 models in Django Admin with list displays, filters, search fields, inlines, and review moderation actions; built repeatable `seed_data` command populating 8 categories, 24 authors, 18 books, 6 users (1 admin + 5 readers), and 18 ratings.
- **Commands Executed:** `seed_data` (twice), `manage.py test tests.test_admin_seed -v 2`
- **Database Changes:** Populated initial sample/demo catalogue and user data idempotently.
- **Tests Executed:** `test_seed_data_is_idempotent`, `test_admin_panel_crud_workflow`.
- **Test Results:** PASSED (2/2).
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stage 7 — User Authentication
- **Files Created:**
  - `core/decorators.py`, `accounts/forms.py`, `accounts/views.py`, `accounts/urls.py`, `templates/accounts/register.html`, `templates/accounts/login.html`, `templates/base.html`, `static/css/library.css`, `static/js/library.js`, `dashboard/views.py`, `dashboard/urls.py`, `templates/dashboard/user_dashboard.html`, `templates/dashboard/admin_dashboard.html`, `tests/test_accounts.py`
- **Files Modified:**
  - `config/urls.py`, `templates/landing.html`, `docs/stage_tracker.md`
- **Features Implemented:** Secure registration (forced `reader` role, unique email check, PBKDF2 password hashing, atomic profile & default reading list creation), login, POST logout, `@login_required` & `@admin_required` RBAC.
- **Commands Executed:** `manage.py test tests.test_accounts -v 2`
- **Database Changes:** None beyond Stage 5 schema.
- **Tests Executed:** 9 authentication & RBAC tests in `tests/test_accounts.py`.
- **Test Results:** PASSED (9/9).
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stage 8 — User Profiles and Interests
- **Files Created:**
  - `templates/accounts/profile.html`
- **Files Modified:**
  - `accounts/forms.py`, `accounts/views.py`, `tests/test_accounts.py`, `docs/stage_tracker.md`
- **Features Implemented:** Profile editing (`full_name`, `preferred_language`, `bio`, `profile_image` size check) and genre/category `UserInterests` multi-selection persisted transactionally.
- **Commands Executed:** `manage.py test tests.test_accounts tests.test_admin_seed tests.test_database -v 2`
- **Database Changes:** Verified updates to `user_profiles` and `user_interests`.
- **Tests Executed:** `test_profile_and_interests_update_persists` + full regression suite (20 tests).
- **Test Results:** PASSED (20/20).
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stages 9–12 — External Book API, Catalogue Management, PDF Upload/Access & Search/Filtering
- **Files Created:**
  - `core/validators.py`, `library/services.py`, `library/forms.py`, `library/views.py`, `library/urls.py`, `library/migrations/0002_alter_book_pdf_file.py`
  - `templates/library/explore.html`, `book_detail.html`, `api_import.html`, `manage_books.html`, `book_form.html`, `upload_pdf.html`, `manage_taxonomy.html`, `book_confirm_delete.html`
  - `tests/test_books.py`
- **Files Modified:**
  - `library/models.py`, `config/urls.py`, `templates/base.html`, `templates/landing.html`, `docs/stage_tracker.md`
- **Features Implemented:** Open Library search/import client with timeout, retry, cache, duplicate prevention, and `APIImportLog`; paginated multi-filter book catalogue (`title`, `author`, `category`, `ISBN`, `language`, `access`, `sort`); admin CRUD + PDF validation (`.pdf`, MIME, `%PDF-` magic header, `pypdf` parse, max size, UUID filenames, authenticated streaming, cleanup on delete).
- **Commands Executed:** `makemigrations library`, `migrate`, `manage.py test tests.test_books -v 2`
- **Database Changes:** Altered `books.pdf_file` field upload_to/validator (no DDL column break).
- **Tests Executed:** 5 comprehensive tests covering catalogue filters, Open Library import/duplicate/timeout, PDF upload validation, RBAC, secure download, and deletion cleanup.
- **Test Results:** PASSED (5/5).
- **Known Errors:** `CacheKeyWarning` on memcached-style cache key containing spaces.
- **Fixes Applied:** Hashed cache keys with SHA-256 in `library/services.py`.
- **Remaining Limitations:** Google Books secondary provider is configurable via `.env` and not required when Open Library is primary.
- **Stage Status:** **PASSED**

---

## Stages 13–15 — Personal Reading Lists, Ratings & Reviews, and Reading History
- **Files Created:**
  - `reading/forms.py`, `reading/views.py`, `reading/urls.py`, `templates/reading/lists.html`, `templates/reading/history.html`
  - `reviews/forms.py`, `reviews/views.py`, `reviews/urls.py`, `templates/reviews/my_reviews.html`, `templates/reviews/moderate.html`
  - `tests/test_reading.py`, `tests/test_reviews.py`
- **Files Modified:**
  - `config/urls.py`, `templates/base.html`, `library/views.py`, `templates/library/book_detail.html`, `docs/stage_tracker.md`
- **Features Implemented:** Custom user-isolated reading lists (create, rename, delete, add/remove with duplicate prevention), single rating (1–5) per user per book with edit/delete, dynamic average & star distribution, admin review moderation, reading status (`not_started`, `currently_reading`, `completed`) & 0–100% progress with automatic timestamps.
- **Commands Executed:** `manage.py test tests.test_reading tests.test_reviews -v 2`
- **Database Changes:** Verified writes to `reading_lists`, `reading_list_items`, `reading_history`, and `ratings`.
- **Tests Executed:** 4 integration tests covering list isolation, duplicate prevention, rating constraints/averages, review ownership, and progress state transitions.
- **Test Results:** PASSED (4/4).
- **Known Errors:** Malformed nested `<form>` inside `.d-flex` in `book_detail.html`.
- **Fixes Applied:** Separated submit and delete forms cleanly in `templates/library/book_detail.html`.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stages 16–19 — Content-Based, Collaborative, Hybrid Recommendation Engine & Evaluation
- **Files Created:**
  - `recommendations/engine.py`, `recommendations/evaluation.py`, `recommendations/views.py`, `recommendations/urls.py`
  - `core/management/commands/evaluate_recommendations.py`
  - `templates/recommendations/for_you.html`, `templates/recommendations/evaluation.html`, `tests/test_recommendations.py`
- **Files Modified:**
  - `config/urls.py`, `templates/base.html`, `library/views.py`, `templates/library/book_detail.html`, `docs/stage_tracker.md`
- **Features Implemented:** TF-IDF (`TfidfVectorizer` unigrams/bigrams) + cosine similarity content engine (`similar_books` & user profile vector); user-based collaborative filtering with mean-centered + midpoint-centered fallback for sparse datasets; normalized `0.60 * Content + 0.40 * Collaborative` hybrid blender with cold-start interest/popularity fallback and explainable reasons; leakage-free offline evaluator (`Precision@5=0.1600`, `Recall@5=0.8000`, `F1@5=0.2667`, `NDCG@5=0.7262`, `Coverage=0.8333`, `Diversity=0.9404` on seeded dataset).
- **Commands Executed:** `manage.py test tests.test_recommendations -v 2`, `manage.py evaluate_recommendations --k 5`
- **Database Changes:** Verified `RecommendationLog` persistence.
- **Tests Executed:** 5 recommendation & evaluation tests.
- **Test Results:** PASSED (5/5).
- **Known Errors:** Initial CF test failed when a 2-rating user had zero dot-product against a uniform-rating peer under pure user-mean centering.
- **Fixes Applied:** Added neutral-midpoint (`rating - 3.0`) cosine similarity fallback in `CollaborativeFilteringRecommender.predict_for_user` when user-mean centering finds no positive peers.
- **Remaining Limitations:** Offline evaluation is a historical split proxy, not live A/B satisfaction proof.
- **Stage Status:** **PASSED**

---

## Stages 20–21 — User Dashboard & Administrative Analytics Dashboard
- **Files Created:**
  - `templates/dashboard/manage_users.html`, `tests/test_dashboards.py`
- **Files Modified:**
  - `dashboard/views.py`, `dashboard/urls.py`, `templates/dashboard/user_dashboard.html`, `templates/dashboard/admin_dashboard.html`, `templates/base.html`, `docs/stage_tracker.md`
- **Features Implemented:** Dynamic user dashboard (activity stats, recently accessed, currently reading, saved books, top-rated books, personalized hybrid recommendations); restricted `@admin_required` analytics dashboard (totals, popular books, active users, recent API imports, Chart.js bar & doughnut charts via `json_script`); Manage Users console with active/inactive toggle.
- **Commands Executed:** `manage.py test tests.test_dashboards -v 2`
- **Database Changes:** None.
- **Tests Executed:** 2 tests verifying dynamic user dashboard updates and admin dashboard SQL aggregate parity + RBAC.
- **Test Results:** PASSED (2/2).
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** None.
- **Stage Status:** **PASSED**

---

## Stage 22 — DBMS SQL Implementation
- **Files Created:**
  - `database/schema_documentation.sql`, `database/views.sql`, `database/triggers.sql`, `database/indexes.sql`, `database/procedures_mysql_reference.sql`, `database/validation_queries.sql`
  - `core/management/commands/run_sql_validation.py`, `docs/sql_queries.md`
- **Files Modified:**
  - `docs/stage_tracker.md`
- **Features Implemented:** 3 SQL views (`v_book_summary`, `v_user_reading_activity`, `v_category_metrics`), 2 triggers (`trg_reading_history_auto_complete`, `trg_reading_history_set_started`), 3 composite indexes, DML `BEGIN...ROLLBACK` script, MySQL stored procedure reference, and 26 executed SQL queries (`Q01`–`Q26`) including `EXPLAIN QUERY PLAN`.
- **Commands Executed:** `manage.py run_sql_validation`
- **Database Changes:** Views, triggers, and composite indexes created in `db.sqlite3`.
- **Tests Executed:** All 26 SQL queries + trigger mutation/rollback test.
- **Test Results:** PASSED (26/26 queries + trigger + rollback verified).
- **Known Errors:** Initial `Q14` double-counted `completed_books` (`16` instead of `4`) due to two 1:N joins (`reading_history` and `ratings`).
- **Fixes Applied:** Switched `Q14` to `COUNT(DISTINCT CASE ...)` and scalar `SUM` subquery; re-verified `('alice', 4, 4, 4, 400)`.
- **Remaining Limitations:** Stored procedures documented in `procedures_mysql_reference.sql` for MySQL 8.x target (SQLite does not support `CREATE PROCEDURE`).
- **Stage Status:** **PASSED**

---

## Stages 23–24 — Security, Validation, Performance & Complete System Testing
- **Files Created:**
  - `tests/test_security.py`, `tests/test_e2e.py`
- **Files Modified:**
  - `config/settings.py`, `docs/stage_tracker.md`
- **Features Implemented:** Production SSL/HSTS/cookie security flags (`when not DEBUG`), SQLi/XSS/CSRF/RBAC/pagination/DB-outage tests, complete end-to-end reader and admin journeys.
- **Commands Executed:** `manage.py check --deploy`, `manage.py test tests -v 2`
- **Database Changes:** None.
- **Tests Executed:** Full 44-test suite across 10 test modules + `check --deploy`.
- **Test Results:** PASSED (`Ran 44 tests in 154.282s — OK`); `check --deploy` returned 6 expected `DEBUG=True` HTTP dev warnings.
- **Known Errors:** None.
- **Fixes Applied:** None.
- **Remaining Limitations:** Local development runs with `DEBUG=True` over HTTP; deploy warnings resolve when `DJANGO_DEBUG=False` behind HTTPS.
- **Stage Status:** **PASSED**

---

## Stage 25 — Documentation & Final Delivery
- **Files Created:**
  - `docs/recommendation_engine.md`, `docs/test_report.md`, `docs/installation.md`, `docs/user_manual.md`, `README.md`
- **Files Modified:**
  - `docs/stage_tracker.md`, `docs/verification_log.md`
- **Features Implemented:** Complete academic & user documentation, installation/backup instructions, formal 32-row Test Case Matrix, and final live server & DB verification.
- **Stage Status:** **PASSED**
