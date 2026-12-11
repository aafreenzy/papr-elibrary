# Stage 1: Software Requirements Specification (SRS)

**Project:** Digital Library with Hybrid Book Recommendation System  
**Version:** 1.0  
**Target Stack:** Python 3.11, Django 5.x, MySQL 8.x (InnoDB, `utf8mb4`), Bootstrap 5, Pandas/NumPy/Scikit-learn  

---

## 1. Purpose and Scope
The **Digital Library with Recommendation System** is a database-driven web application designed as a B.Tech CSE DBMS Mini Project. It demonstrates rigorous relational database modeling (3NF normalization, foreign-key integrity, indexing, transactions, views, triggers, stored procedures, and SQL analytics) while providing a complete online reading platform where users discover books, organize reading lists, rate and review titles, track reading progress, read legally available PDFs or external links, and receive explainable hybrid book recommendations.

### System Boundaries
- **In Scope:**
  - User registration, authentication, profile management, and reading interest selection.
  - Relational book catalogue stored in MySQL 8.x with authors, categories, and metadata.
  - External book metadata search and import from **Open Library API** (with optional Google Books fallback) persisted into MySQL.
  - Administrator upload and authenticated user access to legally distributable PDF books, plus legitimate external reading URLs.
  - Multi-criteria search, filtering, sorting, and pagination.
  - Personal reading lists, reading progress tracking, and ratings/reviews.
  - Hybrid recommendation engine combining TF-IDF Content-Based Filtering and User-Item Collaborative Filtering, plus offline evaluation.
  - Role-separated User Dashboard and Administrative Analytics Dashboard.
  - Executable MySQL SQL script suite (DDL, constraints, 25+ queries, joins, subqueries, aggregates, views, triggers, procedures, transactions, `EXPLAIN`).
- **Out of Scope:**
  - Unauthorized scraping or pirated full-book downloads.
  - Payment processing, DRM encryption, or native mobile apps.
  - Distributed multi-node database clustering or cloud object storage (local media storage is used).

---

## 2. User Roles
1. **Guest (Unauthenticated Visitor):**
   - View the landing page, public book catalogue, search/filter books, and view book detail pages.
   - Register a new reader account or log in.
   - Cannot access personal dashboards, reading lists, history, ratings submission, recommendations, or protected PDF downloads.
2. **Registered Reader (`role='reader'`):**
   - Full access to personal profile, language preference, and category/genre interests.
   - Manage personal reading lists (create, rename, add/remove books).
   - Submit, edit, and delete own ratings (1–5) and reviews.
   - Track reading status (`not_started`, `currently_reading`, `completed`) and progress (0–100%).
   - Receive personalized hybrid recommendations with explanations.
   - Access permitted PDF downloads/in-browser viewer and external reading links.
   - View dynamic personal User Dashboard.
3. **Administrator (`role='admin'` / `is_staff=True`):**
   - All Reader capabilities plus administrative privileges.
   - Create, update, and delete books, authors, and categories (via custom Admin UI and Django Admin).
   - Upload legally distributable PDF files with MIME/extension/size validation.
   - Import books from external metadata APIs into MySQL.
   - View and manage user accounts (activate/deactivate, view role) and moderate reviews/ratings.
   - Access Administrative Analytics Dashboard and monitor catalogue, import, and upload activity.

---

## 3. Functional Requirements & Module Mapping

| Req ID | Requirement Description | Priority | Assigned Module(s) | Acceptance Criterion |
|---|---|---|---|---|
| FR-01 | User registration with unique username/email, email validation, and strong password hashing | High | `accounts` | Valid registration creates User + Profile; duplicate email or weak password rejected |
| FR-02 | Secure login, logout, session management, and role-based access control | High | `accounts`, `core` | Anonymous users redirected from protected views; readers blocked from admin routes |
| FR-03 | User profile management (full name, bio, image, preferred language) and category interests | High | `accounts` | Profile and `UserInterests` persist in MySQL for the logged-in user |
| FR-04 | Book catalogue browsing with cover images, authors, categories, pagination, and sorting | High | `library` | All catalogue entries fetched dynamically from MySQL with pagination |
| FR-05 | Multi-criteria search & filtering (title, author, category, ISBN, language) + sorting | High | `library` | Combined filters execute via parameterized ORM queries and return accurate paginated results |
| FR-06 | External book metadata search & import via Open Library API (and optional Google Books) | High | `library` | Search returns metadata; import saves into MySQL without duplicates; API failures logged & handled gracefully |
| FR-07 | Administrator CRUD for books, authors, and categories (Custom UI + Django Admin) | High | `library`, `dashboard` | Admins can create, edit, delete catalogue entities; changes reflect immediately |
| FR-08 | Administrator PDF upload (PDF-only, MIME check, size limit, unique filename) & secure reader access | High | `library` | Non-PDF/oversized files rejected; valid PDFs served only to authenticated users without path traversal |
| FR-09 | Personal reading lists (create, rename, add/remove book, duplicate prevention, user isolation) | High | `reading` | Duplicate items in same list blocked; cross-user list access returns 403/404 |
| FR-10 | Ratings (1–5) & reviews (one per user per book, edit/delete own, average & distribution) | High | `reviews` | DB unique constraint enforces 1 rating/user/book; CHECK enforces 1–5; aggregates accurate |
| FR-11 | Reading history & progress tracking (`not_started`, `currently_reading`, `completed`, 0–100%) | High | `reading` | Progress outside 0–100 rejected; completion timestamp set on completion; persists across sessions |
| FR-12 | Content-based recommendation engine using TF-IDF & cosine similarity on book metadata | High | `recommendations` | Controlled test ranks similar books higher than unrelated books; excludes completed books |
| FR-13 | Collaborative filtering using user-item rating matrix with sparsity & cold-start handling | High | `recommendations` | Similar users' ratings influence recommendations; held-out ratings never leak |
| FR-14 | Hybrid recommendation engine (`0.60 * Content + 0.40 * Collaborative`) with normalized scores & reasons | High | `recommendations` | Combines normalized signals, handles cold-start gracefully, logs/displays explainable reasons |
| FR-15 | Offline recommendation evaluation (Precision@K, Recall@K, F1, NDCG@K, Coverage, Diversity) | Medium | `recommendations` | Reproducible train/test evaluation script/command runs without errors on sample & sparse data |
| FR-16 | Dynamic User Dashboard displaying reading stats, recent/saved/completed/top-rated books & recommendations | High | `dashboard`, `reading`, `recommendations` | Every metric queried live from MySQL and updates upon user actions |
| FR-17 | Restricted Admin Dashboard with totals, popular books, active users, recent imports, upload stats & charts | High | `dashboard` | Metrics match direct MySQL aggregate queries; non-admin access denied |
| FR-18 | Review moderation and user management by Administrators | Medium | `reviews`, `accounts`, `dashboard` | Admins can moderate/remove inappropriate reviews and toggle user active status |
| FR-19 | Academic DBMS SQL script suite (25+ queries, joins, subqueries, aggregates, views, triggers, procedures, EXPLAIN) | High | `database` | All SQL scripts execute cleanly against MySQL 8.x and match documented expected results |

---

## 4. Non-Functional Requirements

| NFR ID | Category | Requirement | Verification Target |
|---|---|---|---|
| NFR-01 | Database Integrity | Primary database must be MySQL 8.x (`InnoDB`, `utf8mb4`), normalized to 3NF with explicit FKs, UNIQUE, NOT NULL, CHECK constraints | Inspected via `SHOW CREATE TABLE`, `SHOW INDEX`, and negative constraint tests |
| NFR-02 | Security | CSRF protection, Django PBKDF2 password hashing, ORM parameterization, XSS escaping, RBAC, env-based secrets, safe file handling | Security test suite + `python manage.py check --deploy` |
| NFR-03 | Performance | Paginated catalogue/search views, `select_related`/`prefetch_related` to avoid N+1 queries, targeted B-tree indexes verified with `EXPLAIN` | `EXPLAIN` plans and query count checks |
| NFR-04 | Reliability & Resilience | External API timeouts/retries/logging; atomic DB transactions (`transaction.atomic()`) on multi-table writes | API failure mocks & transaction rollback tests |
| NFR-05 | Usability & Responsiveness | Clean Bootstrap 5 UI (deep navy, warm cream, muted teal), responsive across desktop/tablet/mobile, empty/loading/error states | Responsive layout checks and end-to-end UI tests |
| NFR-06 | Maintainability & Academic Clarity | Modular 7-app Django architecture, readable commented Python code, complete technical & user documentation | Code review & clean-install verification |

---

## 5. Key Use Cases
1. **UC-01 Register & Configure Interests:** User registers -> profile auto-created -> user selects favorite categories -> recommendations adapt to preferences.
2. **UC-02 Discover & Save Book:** User searches catalogue by title/genre/author -> inspects book detail -> adds book to a custom reading list.
3. **UC-03 Import Book from Open Library (Admin/Authenticated Import):** Admin searches Open Library API -> previews metadata -> imports book + authors + categories transactionally into MySQL -> `APIImportLogs` records outcome.
4. **UC-04 Read & Track Progress:** User downloads/views uploaded PDF (or opens external reading URL) -> updates status to `currently_reading` (50%) and later `completed` (100%) -> timestamps update in `ReadingHistory`.
5. **UC-05 Rate & Review:** User submits 1–5 star rating and review -> book's average rating updates -> user can edit or delete own review.
6. **UC-06 Receive Explainable Recommendations:** System computes normalized Content-Based and Collaborative scores, blends with configurable weights (`0.60 / 0.40`), falls back cleanly for cold-start users, logs recommendations, and shows human-readable reasons.
7. **UC-07 Admin Catalogue & Analytics:** Admin uploads PDF, edits book metadata, moderates reviews, and monitors live SQL-backed statistics on Admin Dashboard.

---

## 6. Assumptions and Constraints
- **Database Engine:** MySQL Server 8.x (`8.3` detected on host) must be used for development, runtime, and testing—SQLite must not be substituted.
- **Python Runtime:** Python 3.11 (`C:\Users\Aafre\AppData\Local\Programs\Python\Python311\python.exe` detected on host) will be used to build the project virtual environment for full compatibility with Django 5.x, `mysqlclient` / MySQL drivers, Pandas, NumPy, and Scikit-learn.
- **Legal Content:** Only public-domain, Creative Commons, or user-authorized sample PDFs and official Open Library / Google Books preview/reading links are used.
- **External Connectivity:** Open Library API requires outbound internet access when live-importing; when offline or rate-limited, cached/imported MySQL records continue working seamlessly.
- **Secrets Management:** Database passwords, Django `SECRET_KEY`, and optional Google Books API keys are stored in `.env` (excluded from Git), never hardcoded in source files.

---

## 7. Requirements Traceability Matrix (Summary)
Every stated objective in Section 2 of the project specification maps to at least one requirement (`FR-01`–`FR-19`), one Django app (`accounts`, `library`, `reading`, `reviews`, `recommendations`, `dashboard`, `core`), and at least one verification test in the Master Test Case Matrix (`TC01`–`TC30`).
