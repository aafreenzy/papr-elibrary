<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:1a1a2e,50:16213e,100:0f3460&height=200&section=header&text=papr&fontSize=90&fontColor=e94560&animation=fadeIn&fontAlignY=38&desc=Your%20Digital%20Library%2C%20Supercharged%20with%20AI&descAlignY=60&descSize=18&descColor=a8b2d8" width="100%"/>

<br/>

[![Django](https://img.shields.io/badge/Django-5.2-092E20?style=for-the-badge&logo=django&logoColor=white)](https://djangoproject.com)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-TF--IDF%20%2B%20CF-F7931E?style=for-the-badge&logo=scikit-learn&logoColor=white)](https://scikit-learn.org)

[![Tests](https://img.shields.io/badge/Tests-58%2F58%20Passing-00C853?style=for-the-badge&logo=checkmarx&logoColor=white)](#-test-results)
[![Tables](https://img.shields.io/badge/DB%20Tables-14%20%7C%203NF-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](#-database-schema)
[![CRUD](https://img.shields.io/badge/CRUD-Full%20Operations-e94560?style=for-the-badge)](#-crud-operations)
[![Deployed](https://img.shields.io/badge/Deployed%20on-Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://vercel.com)

<br/>

**DBMS Mini Project** · Full-stack digital library with hybrid AI recommendations, secure PDF management, and a fully normalized relational database.

</div>

---

## 📋 Table of Contents

- [📄 Project Report](#-project-report)
- [🎨 UI/UX Design](#-uiux-design)
- [🔧 CRUD Operations](#-crud-operations)
- [🗄️ Database Schema](#️-database-schema)
- [🧠 Recommendation Engine](#-recommendation-engine)
- [⚡ Quick Start](#-quick-start)
- [🌐 Deployment](#-deployment)
- [🧪 Test Results](#-test-results)

---

## 📄 Project Report

### Overview

**papr** is a full-stack database-driven digital library platform. Users discover books, manage reading lists, track reading progress, write reviews, and receive personalized AI-powered book recommendations — all backed by a 3NF normalized relational database.

### Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Django 5.2, Python 3.11 | MVC framework, business logic, ORM |
| Database | SQLite 3 (dev) / MySQL 8.x / PostgreSQL (prod) | Persistent relational storage |
| ML / Data | scikit-learn, pandas, numpy | TF-IDF vectorization, cosine similarity, CF |
| Frontend | Bootstrap 5.3, Bootstrap Icons, Chart.js 4 | Responsive UI, data visualizations |
| External APIs | Open Library API | Book metadata search & import |
| Security | CSRF, PBKDF2 hashing, ORM parameterization, whitenoise | Protection against SQLi, XSS, CSRF |
| Deployment | Vercel + Neon Postgres | Serverless hosting, cloud database |

### System Architecture

```
Browser ──HTTPS + CSRF──▶ Django Middleware (Auth, Session, CSRF, Security)
                                    │
                            URL Router (config/urls.py)
                                    │
                 ┌──────────────────┼──────────────────┐
                 ▼                  ▼                  ▼
          accounts app         library app       recommendations app
          (auth, RBAC)      (books, PDF, API)    (TF-IDF + CF engine)
                 │                  │                  │
                 └──────────────────┼──────────────────┘
                                    ▼
                        Django ORM (transaction.atomic)
                                    │
                        SQLite / MySQL / PostgreSQL
```

**7 modular Django apps:**

| App | Responsibility |
|---|---|
| `core` | Shared decorators, validators, management commands |
| `accounts` | Custom User model, profiles, interests, Google OAuth |
| `library` | Book catalogue, search, Open Library import, PDF handling |
| `reading` | Reading lists, progress tracking, highlights |
| `reviews` | Ratings, reviews, moderation |
| `recommendations` | TF-IDF + Collaborative Filtering hybrid engine |
| `dashboard` | Reader dashboard & Admin analytics |

### Key Features

- 🔐 **Authentication & RBAC** — Custom `User` model with `reader` / `admin` roles, PBKDF2 hashing, Google OAuth, onboarding flow
- 📖 **Book Catalogue** — Multi-filter search (title, author, category, ISBN, language), sorting, pagination
- 🌐 **Open Library Integration** — Search and import metadata with duplicate detection, timeout handling, and audit logs
- 📄 **Secure PDF Management** — Magic-byte + MIME + size validation, UUID filenames, authenticated streaming
- ⭐ **Reviews & Progress** — 1–5 star ratings (1 per user/book, DB-enforced), reading status and `0–100%` progress
- 🧠 **Hybrid Recommendations** — TF-IDF Content-Based (60%) + User Collaborative Filtering (40%) with explainable reasons
- 📊 **Dual Dashboards** — Reader activity dashboard and Admin analytics with live Chart.js visualizations
- 🗄️ **DBMS SQL Suite** — 14 tables, views, triggers, indexes, ACID transactions, 26 validation queries

---

## 🎨 UI/UX Design

### Design System

| Element | Value | Usage |
|---|---|---|
| Primary Accent | `#e94560` (Crimson Red) | CTAs, active states, highlights |
| Background Dark | `#1a1a2e` / `#16213e` | Page background, navbars |
| Background Light | `#f8f4ef` (Warm Cream) | Card backgrounds, content areas |
| Text Primary | `#a8b2d8` (Soft Blue-Gray) | Body text on dark backgrounds |
| Success | `#00C853` | Completed states, test passes |
| Framework | Bootstrap 5.3 | Responsive grid, components |
| Icons | Bootstrap Icons | Consistent iconography |
| Charts | Chart.js 4 | Dashboard visualizations |

### Page Structure

```
Landing Page (/)
│
├── /accounts/register        → Registration + onboarding wizard
├── /accounts/login           → Login (email/password + Google OAuth)
│
├── /books/                   → Catalogue (search, filter, sort, paginate)
│   ├── /books/<id>/          → Book detail (cover, authors, ratings, PDF)
│   ├── /books/add/           → [Admin] Add book form
│   ├── /books/<id>/edit/     → [Admin] Edit book form
│   ├── /books/import/        → [Admin] Open Library API import
│   └── /books/upload-pdf/    → [Admin] Secure PDF upload
│
├── /reading/lists/           → Personal reading lists (create, rename, manage)
│   └── /reading/progress/    → Reading history & progress tracker
│
├── /reviews/<book_id>/       → Submit / edit / delete rating + review
│   └── /reviews/moderate/    → [Admin] Review moderation panel
│
├── /recommendations/         → AI-powered personalized recommendations
│
└── /dashboard/
    ├── /dashboard/           → Reader: stats, recent reads, recommendations
    └── /dashboard/admin-analytics/ → [Admin] System-wide analytics + charts
```

### Responsive Design

- Mobile-first Bootstrap 5.3 grid — works on mobile, tablet, and desktop
- Empty states, loading states, and error messages on every view
- Chart.js visualizations for rating distributions and reading activity
- Paginated lists to prevent overloaded pages

### User Roles & Access

```
Guest            → View catalogue, book details, landing page
Registered Reader → Full personal features (lists, progress, ratings, recommendations, dashboard)
Administrator    → Everything + book CRUD, PDF upload, API import, review moderation, admin analytics
```

---

## 🔧 CRUD Operations

Every entity in the system supports full **Create, Read, Update, Delete** operations with proper authorization checks.

### Books

| Operation | Who | URL | Method |
|---|---|---|---|
| **Create** | Admin | `/books/add/` | `POST` |
| **Create via API** | Admin | `/books/import/` | `POST` |
| **Read (list)** | Anyone | `/books/` | `GET` |
| **Read (detail)** | Anyone | `/books/<id>/` | `GET` |
| **Update** | Admin | `/books/<id>/edit/` | `POST` |
| **Delete** | Admin | `/books/<id>/delete/` | `POST` |

### Users & Profiles

| Operation | Who | URL | Method |
|---|---|---|---|
| **Create** | Anyone | `/accounts/register/` | `POST` |
| **Read** | Owner / Admin | `/accounts/profile/` | `GET` |
| **Update** | Owner | `/accounts/profile/edit/` | `POST` |
| **Delete / Deactivate** | Admin | `/dashboard/users/<id>/toggle/` | `POST` |

### Reading Lists

| Operation | Who | URL | Method |
|---|---|---|---|
| **Create** | Reader | `/reading/lists/create/` | `POST` |
| **Read** | Owner | `/reading/lists/` | `GET` |
| **Update (rename)** | Owner | `/reading/lists/<id>/rename/` | `POST` |
| **Delete** | Owner | `/reading/lists/<id>/delete/` | `POST` |
| **Add book** | Owner | `/reading/lists/add/<book_id>/` | `POST` |
| **Remove book** | Owner | `/reading/lists/<id>/remove/<book_id>/` | `POST` |

### Ratings & Reviews

| Operation | Who | URL | Method |
|---|---|---|---|
| **Create** | Reader | `/reviews/<book_id>/` | `POST` |
| **Read** | Anyone | `/books/<id>/` (embedded) | `GET` |
| **Update** | Owner | `/reviews/<book_id>/edit/` | `POST` |
| **Delete** | Owner / Admin | `/reviews/<id>/delete/` | `POST` |
| **Moderate** | Admin | `/reviews/moderate/` | `POST` |

### Reading Progress

| Operation | Who | URL | Method |
|---|---|---|---|
| **Create / Update** | Reader | `/reading/progress/<book_id>/` | `POST` |
| **Read** | Owner | `/dashboard/` (embedded) | `GET` |
| **Delete** | Owner | `/reading/progress/<book_id>/remove/` | `POST` |

### Data Validation on Every Operation

- **Django Forms / ModelForms** validate all input before saving
- **DB-level constraints** (UNIQUE, CHECK, FK) enforce integrity independently of application code
- **CSRF tokens** required on all state-changing POST requests
- **Role checks** (`@login_required`, `@admin_required`, ownership checks) on every view

---

## 🗄️ Database Schema

### Entity-Relationship Overview

```
USERS ──1:1──▶ USER_PROFILES
  │
  ├──1:N──▶ RATINGS ◀──N:1── BOOKS
  ├──1:N──▶ READING_LISTS ──1:N──▶ READING_LIST_ITEMS ◀──N:1── BOOKS
  ├──1:N──▶ READING_HISTORY ◀──N:1── BOOKS
  ├──1:N──▶ RECOMMENDATION_LOGS ◀──N:1── BOOKS
  └──M:N──▶ CATEGORIES (via USER_INTERESTS)
                │
BOOKS ──M:N──▶ AUTHORS (via BOOK_AUTHORS)
BOOKS ──M:N──▶ CATEGORIES (via BOOK_CATEGORIES)
BOOKS ──1:N──▶ API_IMPORT_LOGS
```

### All 14 Tables

| # | Table | Key Fields | Constraints |
|---|---|---|---|
| 1 | `users` | `user_id PK`, `username UK`, `email UK`, `role`, `is_active` | UNIQUE username + email |
| 2 | `user_profiles` | `profile_id PK`, `user_id FK+UK`, `full_name`, `preferred_language` | 1:1 with users, CASCADE delete |
| 3 | `books` | `book_id PK`, `title`, `isbn UK`, `language`, `source`, `pdf_file` | UNIQUE isbn (nullable) |
| 4 | `authors` | `author_id PK`, `author_name`, `biography`, `birth_year` | — |
| 5 | `book_authors` | `id PK`, `book_id FK`, `author_id FK`, `author_order` | UNIQUE `(book_id, author_id)` |
| 6 | `categories` | `category_id PK`, `category_name UK`, `slug UK` | UNIQUE name + slug |
| 7 | `book_categories` | `id PK`, `book_id FK`, `category_id FK` | UNIQUE `(book_id, category_id)` |
| 8 | `user_interests` | `interest_id PK`, `user_id FK`, `category_id FK`, `preference_weight` | UNIQUE `(user_id, category_id)` |
| 9 | `ratings` | `rating_id PK`, `user_id FK`, `book_id FK`, `rating`, `review_text`, `is_approved` | UNIQUE `(user_id, book_id)`, CHECK `rating BETWEEN 1 AND 5` |
| 10 | `reading_lists` | `list_id PK`, `user_id FK`, `list_name` | UNIQUE `(user_id, list_name)` |
| 11 | `reading_list_items` | `item_id PK`, `list_id FK`, `book_id FK`, `added_at` | UNIQUE `(list_id, book_id)` |
| 12 | `reading_history` | `history_id PK`, `user_id FK`, `book_id FK`, `status`, `progress_percentage`, `started_at`, `completed_at` | UNIQUE `(user_id, book_id)`, CHECK `progress_percentage BETWEEN 0 AND 100` |
| 13 | `recommendation_logs` | `recommendation_id PK`, `user_id FK`, `book_id FK`, `content_score`, `collaborative_score`, `recommendation_score`, `reason` | CASCADE delete |
| 14 | `api_import_logs` | `import_id PK`, `provider`, `book_id FK (nullable)`, `imported_by FK (nullable)`, `status` | SET NULL on delete |

### Normalization — 3NF Compliance

| NF Rule | How it's applied |
|---|---|
| **1NF** — Atomic values | Every column holds a single value. Multi-valued relationships (authors, categories) use junction tables |
| **2NF** — No partial dependencies | All non-key attributes depend on the full composite key (e.g., `book_authors.author_order` depends on the full `(book_id, author_id)` pair) |
| **3NF** — No transitive dependencies | No derived columns stored (e.g., average rating is computed at query time via `v_book_summary` view, not stored) |

### Database Views

```sql
-- v_book_summary: computed avg_rating, rating_count, total_readers per book
-- v_user_reading_activity: per-user stats (completed, active, lists, avg rating given)
-- v_category_metrics: book count + avg rating per category
```

### Triggers

```sql
-- trg_reading_history_auto_complete
-- When progress_percentage reaches 100, automatically sets status = 'completed'
-- and records completed_at timestamp — even on direct SQL updates bypassing ORM.

-- trg_reading_history_set_started
-- When status changes to 'currently_reading' or 'completed' and started_at is NULL,
-- automatically records the started_at timestamp.
```

### Indexes

- Covering indexes on `(book_id, user_id)` in `ratings` and `reading_history` for catalogue queries
- Index on `books.title`, `books.isbn` for search performance
- Index on `reading_history.status` for dashboard filtering
- All verified with `EXPLAIN` plans in `database/validation_queries.sql`

### ACID Transactions

Multi-table operations (e.g., user registration creating `User` + `UserProfile` + default `ReadingList`) all run inside `transaction.atomic()`. If any step fails, the entire operation rolls back — verified by `test_transaction_rollback_reverses_partial_writes`.

### SQL Validation Suite

26 queries executed via `python manage.py run_sql_validation` covering:

| Category | Queries |
|---|---|
| Basic SELECT + WHERE | Q01, Q02 |
| Multi-table JOINs (INNER, LEFT, RIGHT, SELF) | Q03, Q04, Q07, Q08, Q13, Q17, Q24 |
| Aggregate functions (COUNT, AVG, SUM, MIN, MAX, GROUP BY, HAVING) | Q06, Q11, Q12, Q14, Q19, Q20 |
| Subqueries + Correlated subqueries | Q05, Q15, Q16, Q22 |
| Views, Triggers, Transactions | Q09, Q10, Q21, Q23, Q25, Q26 |

---

## 🧠 Recommendation Engine

### How it Works

```
User Profile Vector
(rated books + interests + currently reading)
           │
           ▼
  ┌─────────────────────┐       ┌──────────────────────────┐
  │  Content-Based (60%)│       │ Collaborative Filter (40%)│
  │                     │       │                          │
  │  TF-IDF Vectorizer  │       │  User × Book matrix      │
  │  Cosine Similarity  │       │  Mean-centered cosine    │
  │  S_cb ∈ [0.0, 1.0]  │       │  S_cf ∈ [0.0, 1.0]       │
  └─────────┬───────────┘       └──────────────┬───────────┘
            │                                  │
            └──────────────┬───────────────────┘
                           ▼
         Score = 0.60 × S_cb + 0.40 × S_cf
                           │
                           ▼
            Ranked list with explainable reasons
            Logged in recommendation_logs table
```

### Cold-Start Handling

| User State | Fallback Strategy |
|---|---|
| New user, 0 ratings, has interests | `0.85 × S_cb + 0.15 × popularity score` |
| Brand new, 0 ratings, 0 interests | Pure Bayesian popularity score |
| ≥ 2 ratings, overlapping peers | Full hybrid mode |

### Offline Evaluation Results (K=5)

| Metric | Score | Meaning |
|---|---|---|
| Precision@5 | 0.1600 | 16% of top-5 recommendations match held-out liked books |
| Recall@5 | **0.8000** | 80% of liked books recovered in top-5 |
| F1@5 | 0.2667 | Harmonic mean |
| **NDCG@5** | **0.7262** | Strong rank-quality score (1.0 = perfect ordering) |
| Coverage | 0.8333 | 83% of catalogue books get recommended to someone |
| Diversity | **0.9404** | Recommendations are highly varied (not repetitive) |

---

## ⚡ Quick Start

**1. Clone & install**
```bash
git clone https://github.com/aafreenzy/papr-elibrary.git
cd papr-elibrary
python -m venv .venv
.venv\Scripts\activate      # Windows
pip install -r requirements.txt
```

**2. Configure**
```bash
copy .env.example .env
# Edit .env — set DJANGO_SECRET_KEY at minimum
```

**3. Run**
```bash
python manage.py migrate
python manage.py seed_data   # loads 70 books + 6 demo users
python manage.py runserver
```

Open **http://127.0.0.1:8000**

**Demo credentials (after seed_data):**
```
Admin:  admin@papr.com   /  LibraryDemo@2026
Reader: reader1@papr.com /  LibraryDemo@2026
```

**Verification commands:**
```bash
python manage.py test tests -v 2              # 58 tests
python manage.py run_sql_validation           # 26 SQL queries
python manage.py evaluate_recommendations --k 5   # ML metrics
```

---

## 🌐 Deployment

Deployed on **Vercel** with **Neon Postgres** as the production database.

### Steps

1. Create a free Postgres DB at [neon.tech](https://neon.tech) → copy the connection string
2. At [vercel.com](https://vercel.com) → New Project → import `aafreenzy/papr-elibrary`
3. Set environment variables:

| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | Strong random string ([generate](https://djecrety.ir)) |
| `DJANGO_DEBUG` | `False` |
| `DJANGO_ALLOWED_HOSTS` | `your-project.vercel.app` |
| `DATABASE_URL` | Neon postgres connection string |

4. Deploy — `build_files.sh` runs `collectstatic` and `migrate` automatically.

### Optional API Keys

| API | Variable | Notes |
|---|---|---|
| Google Books | `GOOGLE_BOOKS_API_KEY` | Richer metadata, optional |
| Google OAuth | `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI` | "Sign in with Google", optional |

Open Library works without any key.

---

## 🧪 Test Results

**58 / 58 tests passing · 0 failures · 0 errors**

| Test File | Tests | Coverage |
|---|---|---|
| `test_accounts.py` | 10 | Registration, login, logout, RBAC, profile updates |
| `test_admin_seed.py` | 2 | Admin CRUD, seed data idempotency |
| `test_books.py` | 5 | Catalogue search, Open Library import, PDF upload/validation |
| `test_dashboards.py` | 2 | Reader dashboard, Admin analytics match SQL aggregates |
| `test_database.py` | 8 | Schema constraints, FK enforcement, ACID rollback |
| `test_e2e.py` | 2 | Full user journey + full admin journey end-to-end |
| `test_papr_features.py` | 14 | Google OAuth, onboarding, ML predictor, highlights, PDF privacy |
| `test_reading.py` | 3 | Reading lists, progress transitions, cross-user isolation |
| `test_recommendations.py` | 5 | Content-based, CF, hybrid, cold-start, evaluator |
| `test_reviews.py` | 1 | CRUD, unique constraint, average rating |
| `test_security.py` | 6 | CSRF, XSS escape, SQL injection, pagination, RBAC |

```bash
python manage.py test tests -v 2
# → Ran 58 tests in 181.022s   OK
```

---

## 📚 Documentation Index

| Document | Description |
|---|---|
| [Requirements (SRS)](docs/requirements.md) | Functional & non-functional requirements, 19 FRs, use cases |
| [System Architecture](docs/architecture.md) | Component diagram, MTV structure, all workflows |
| [ER Diagram](docs/er_diagram.md) | Full Mermaid ER diagram, cardinality table |
| [Recommendation Engine](docs/recommendation_engine.md) | Scoring formulas, cold-start rules, offline evaluation |
| [Installation Guide](docs/installation.md) | Step-by-step setup, DB backup & restore |
| [Test Report](docs/test_report.md) | 32 test cases with expected vs actual results |

---

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0f3460,50:16213e,100:1a1a2e&height=100&section=footer" width="100%"/>

Made by Aafreen Khan as the DBMS Mini Project · [aafreenzy](https://github.com/aafreenzy)

</div>
