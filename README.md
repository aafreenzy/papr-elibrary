# Digital Library with Hybrid Book Recommendation System

**B.Tech Computer Science and Engineering — DBMS Mini Project**

A full-stack, database-driven Digital Library web application built with **Django 5.2**, **Bootstrap 5**, **Pandas/NumPy/Scikit-learn**, and a **3NF normalized relational database** (SQLite 3 active per user approval with `PRAGMA foreign_keys = ON`; MySQL 8.x `InnoDB`/`utf8mb4` supported via `.env`).

---

## Key Features
- **Authentication & RBAC:** Custom `User` model (`reader` / `admin`), PBKDF2 password hashing, profile & genre interest management, CSRF/XSS/SQLi protection.
- **Book Catalogue & Search:** Multi-filter search (`title`, `author`, `category`, `ISBN`, `language`, `format`), sorting, and pagination.
- **Open Library Integration:** Search Open Library API and import book metadata transactionally with duplicate detection, caching, timeout handling, and `APIImportLog` auditing.
- **Secure PDF Management:** Admin-only `.pdf` upload with magic-byte (`%PDF-`), MIME, `pypdf`, and size validation, UUID filenames, and authenticated streaming/download.
- **Reading Lists, Reviews & Progress:** Private custom reading lists, 1–5 star ratings (1 per user per book), rating distribution, admin review moderation, and reading progress (`0–100%`) with timestamps.
- **Hybrid Recommendation Engine:** Combines TF-IDF Cosine Similarity Content-Based Filtering (`0.60`) and User-Based Collaborative Filtering (`0.40`) with cold-start fallbacks, explainable reasons, and offline evaluation (`Precision@K`, `Recall@K`, `F1@K`, `NDCG@K`, `Coverage`, `Diversity`).
- **Dynamic Dashboards:** Reader activity dashboard and restricted Admin Analytics Dashboard with Chart.js visualizations.
- **DBMS SQL Suite:** 14 normalized 3NF tables, views, triggers, covering indexes, ACID transactions, and 26 executed SQL validation queries (`database/`).

---

## Quick Start
```powershell
cd C:\Users\Aafre\.gemini\antigravity\scratch\digital_library
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_data
.\.venv\Scripts\python.exe manage.py runserver
```

## Verification Commands
```powershell
.\.venv\Scripts\python.exe manage.py test tests -v 2
.\.venv\Scripts\python.exe manage.py run_sql_validation
.\.venv\Scripts\python.exe manage.py evaluate_recommendations --k 5
```

## Documentation Index
- [Requirements Specification (SRS)](docs/requirements.md)
- [System Architecture](docs/architecture.md)
- [ER Diagram](docs/er_diagram.md) & [Relational Schema / 3NF Analysis](docs/schema.md)
- [Executed SQL Queries & EXPLAIN Plans](docs/sql_queries.md)
- [Recommendation Engine & Evaluation](docs/recommendation_engine.md)
- [Master Test Case Report (44/44 Passing)](docs/test_report.md)
- [Installation Guide](docs/installation.md) & [User Manual](docs/user_manual.md)
- [25-Stage Tracker](docs/stage_tracker.md) & [Verification Log](docs/verification_log.md)
