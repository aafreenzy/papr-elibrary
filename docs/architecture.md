# Stage 2: System Architecture

**Project:** Digital Library with Hybrid Book Recommendation System  
**Architecture Style:** Modular Monolithic MTV (Model-Template-View) with Dedicated Service & ML Layers  

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    Client["Web Browser (HTML5 / CSS3 / Bootstrap 5 / JS / Chart.js)"]
    subgraph Django["Django 5.x Application Server"]
        URLs["URL Router (config/urls.py)"]
        Middleware["Auth, Session, CSRF & Security Middleware"]
        subgraph Apps["Modular Django Applications"]
            Core["core (decorators, mixins, validators, utilities)"]
            Accounts["accounts (Custom User, Profiles, Interests, RBAC)"]
            Library["library (Books, Authors, Categories, Search, PDFs, API Import)"]
            Reading["reading (ReadingLists, ReadingListItems, ReadingHistory)"]
            Reviews["reviews (Ratings, Reviews, Aggregation, Moderation)"]
            Recs["recommendations (TF-IDF Content, Collaborative, Hybrid, Evaluation)"]
            Dash["dashboard (User Dashboard, Admin Analytics Dashboard)"]
        end
        Services["Service Layer (OpenLibraryClient, PDFHandler, HybridRecommender)"]
        ORM["Django ORM & Transaction Manager"]
    end

    MySQL[("MySQL 8.3 (InnoDB, utf8mb4)\nTables, FKs, Indexes, Views, Triggers, Procedures")]
    Media[("Local Media Storage\nmedia/books/, media/covers/, media/profiles/")]
    OpenLib["Open Library API (Primary External Metadata)"]
    GoogleBooks["Google Books API (Optional Secondary Metadata)"]

    Client <-->|HTTPS/HTTP + CSRF| Middleware
    Middleware --> URLs
    URLs --> Apps
    Apps --> Services
    Apps --> ORM
    Services --> ORM
    Services -->|HTTPS REST + Retry/Timeout| OpenLib
    Services -.->|Optional Fallback| GoogleBooks
    Services <-->|Validated FileField I/O| Media
    ORM <-->|mysqlclient / SQL| MySQL
```

---

## 2. Django Project & Application Structure

```text
digital_library/
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── config/
│   ├── settings.py          # Environment-driven settings, MySQL 8.x, media, logging, security
│   ├── urls.py              # Root URL routing delegating to each app
│   ├── wsgi.py
│   └── asgi.py
├── core/                    # Shared decorators (@admin_required), mixins, file validators, context processors
├── accounts/                # Custom User model, UserProfile, UserInterest, auth views, profile & admin user views
├── library/                 # Book, Author, Category, BookAuthor, BookCategory, APIImportLog, OpenLibrary service, PDF streaming
├── reading/                 # ReadingList, ReadingListItem, ReadingHistory, progress & list management views
├── reviews/                 # Rating model, review CRUD, aggregation helpers, moderation views
├── recommendations/         # Content-based TF-IDF, Collaborative Filtering, Hybrid engine, RecommendationLog, Evaluator
├── dashboard/               # User dashboard & Admin analytics dashboard (ORM + SQL-verified aggregates + Chart.js data)
├── templates/
│   ├── base.html
│   ├── accounts/
│   ├── library/
│   ├── reading/
│   ├── reviews/
│   ├── recommendations/
│   └── dashboard/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── media/
│   ├── books/
│   ├── covers/
│   └── profiles/
├── database/
│   ├── schema_documentation.sql
│   ├── views.sql
│   ├── triggers.sql
│   ├── procedures.sql
│   ├── indexes.sql
│   ├── sample_data.sql
│   └── validation_queries.sql
├── tests/
│   ├── test_accounts.py
│   ├── test_books.py
│   ├── test_reading.py
│   ├── test_reviews.py
│   ├── test_recommendations.py
│   ├── test_database.py
│   ├── test_security.py
│   └── test_e2e.py
└── docs/
    ├── stage_tracker.md
    ├── verification_log.md
    ├── requirements.md
    ├── architecture.md
    ├── er_diagram.md
    ├── schema.md
    ├── sql_queries.md
    ├── recommendation_engine.md
    ├── test_cases.md
    ├── test_report.md
    ├── user_manual.md
    └── installation.md
```

---

## 3. Component Responsibilities

| Component | Responsibility | Strict Boundary |
|---|---|---|
| **Django Templates + Bootstrap 5** | Presentation, responsive layout, forms, Chart.js rendering, AJAX progress/list updates | No raw SQL or business logic in templates |
| **`core`** | Role decorators, common pagination helpers, PDF MIME/size validation, custom exceptions | Shared utilities only; no domain models |
| **`accounts`** | Authentication, custom `User` (`role`: `reader`/`admin`), `UserProfile`, `UserInterest`, user management | Owns identity and preference tables |
| **`library`** | Catalogue CRUD, search/filter queries, Open Library/Google Books client, duplicate check, protected PDF access | External API is metadata-only; MySQL is source of truth |
| **`reading`** | Personal `ReadingList`, `ReadingListItem`, `ReadingHistory` with `0–100` progress & timestamps | Strictly scoped to `request.user` |
| **`reviews`** | `Rating` (1–5) & review text, unique user-book constraint, average rating & distribution, moderation | Enforces 1 review per user per book |
| **`recommendations`** | TF-IDF cosine similarity, user-item CF, `0.60/0.40` normalized hybrid blender, cold-start fallback, offline evaluator | Never reads held-out test ratings during evaluation; no random fallback |
| **`dashboard`** | Reader personal dashboard & Admin analytics dashboard | All metrics computed dynamically from MySQL |
| **MySQL 8.3 (InnoDB)** | Primary persistent store, ACID transactions, FK integrity, unique/check constraints, indexes, views, triggers, procedures | Django migrations own DDL; `database/*.sql` documents & demonstrates DBMS constructs |

---

## 4. Core Workflows

### 4.1 Request-Response Workflow
1. Browser sends HTTP request (with CSRF token on state-changing `POST` requests).
2. Django middleware handles security headers, session lookup, user authentication, and CSRF verification.
3. `config/urls.py` dispatches to the target app's `urls.py`.
4. View validates permissions (`@login_required`, `@admin_required`, or ownership checks), validates input via Django `Form`/`ModelForm`, and calls service/ORM functions inside `transaction.atomic()` where multi-table writes occur.
5. View renders a Django Template with context data (or returns JSON for AJAX endpoints).

### 4.2 Database Interaction Workflow
1. Django ORM uses `mysqlclient` (`django.db.backends.mysql`) with `utf8mb4` and `STRICT_TRANS_TABLES`.
2. Read-heavy catalogue and dashboard queries use `.select_related()`, `.prefetch_related()`, `.annotate()`, and DB-level pagination (`Paginator`).
3. Multi-table mutations (e.g., user registration creating `User` + `UserProfile` + default `ReadingList`; API import creating `Book` + `Author` + `Category` + `BookAuthor` + `BookCategory` + `APIImportLog`) execute inside `with transaction.atomic():` so partial failures roll back cleanly.

### 4.3 External API Integration Workflow
1. Admin enters title, author, or ISBN query in the API Import console.
2. `OpenLibraryClient` checks short-lived in-memory/DB cache, enforces configurable request timeouts (e.g., 8s) and retry/backoff on transient errors, and queries Open Library Search/ISBN endpoints (with optional Google Books fallback if enabled).
3. Search results are paginated and previewed **without** polluting the catalogue.
4. When Admin clicks **Import**, `BookImportService` checks MySQL for existing `isbn` or normalized `(title, first_author)` to prevent duplicates, downloads/stores cover URL, inserts `Book`, `Author`, `Category`, and junction records atomically, and logs outcome (`success`, `duplicate`, `failed`) in `APIImportLogs`.
5. If external APIs are offline or rate-limited, an informative error is surfaced and logged while the existing MySQL catalogue remains 100% operational.

### 4.4 Hybrid Recommendation Engine Workflow
1. **Candidate Extraction:** Fetch all books from MySQL excluding books the target user has already `completed` (and optionally already rated, per configuration).
2. **Content-Based Scoring (`S_cb`):**
   - Build weighted text corpus per book (`title` + `authors` + `categories` + `description`).
   - Fit `TfidfVectorizer` (English stop words, unigrams+bigrams) and compute cosine similarity against the user's profile vector (weighted by user's high ratings ≥ 4, `currently_reading` books, and `UserInterests` category preferences).
   - Normalize `S_cb` to `[0.0, 1.0]`.
3. **Collaborative Filtering Scoring (`S_cf`):**
   - Build sparse `User × Book` matrix from `Ratings` (excluding held-out ratings in evaluation mode).
   - Apply user-based (or item-based) cosine similarity on mean-centered ratings when minimum interaction thresholds are met (e.g., user has ≥ 2 ratings and ≥ 2 overlapping peers).
   - Predict scores for unrated candidate books and normalize `S_cf` to `[0.0, 1.0]`.
4. **Hybrid Combination & Cold-Start Handling:**
   - Default weights: `W_cb = 0.60`, `W_cf = 0.40` (configurable via settings).
   - If collaborative signal is unavailable/sparse (cold-start user with 0–1 ratings), rely on Content-Based + `UserInterests` + catalogue popularity Bayesian average fallback, clearly tagging the reason.
   - `Hybrid Score = (W_cb * S_cb) + (W_cf * S_cf)` (or normalized active weight blend when CF is inactive).
5. **Explainability & Logging:** Generate deterministic human-readable reasons (e.g., *"Matches your interest in Computer Science and high rating for 'Clean Code' (Content: 0.82, Peer match: 0.74)"*) and persist top recommendations in `RecommendationLogs`.

---

## 5. Dependency & Environment Specification

| Layer | Requirement | Version / Details |
|---|---|---|
| OS | Windows 11 / 10 (cross-platform compatible) | Verified on Windows |
| Python | Python 3.11 (`...\Python311\python.exe`) | Virtual environment `.venv` |
| Web Framework | Django | `>=5.1,<5.3` |
| Database Server | MySQL Server 8.x | Verified `MySQL Server 8.3` installed & listening on `127.0.0.1:3306` |
| MySQL Driver | `mysqlclient` | `>=2.2.4` (Windows wheel available for Python 3.11) |
| Config / Env | `python-dotenv` | `>=1.0.1` |
| ML & Data | `pandas`, `numpy`, `scikit-learn` | Latest Python 3.11 compatible releases |
| HTTP Client | `requests` | `>=2.32.0` |
| Images & PDF | `Pillow`, `pypdf` | Cover image handling & PDF validation/metadata |
| Frontend | Bootstrap 5.3, Bootstrap Icons, Chart.js 4 | CDN / static fallback |
| Testing | Django `TestCase` / `TransactionTestCase`, `coverage` | Executed against MySQL test DB |
