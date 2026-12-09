# Stage 4: Entity-Relationship (ER) Diagram & Conceptual Design

## 1. Mermaid ER Diagram

```mermaid
erDiagram
    USERS ||--|| USER_PROFILES : has
    USERS ||--o{ USER_INTERESTS : selects
    CATEGORIES ||--o{ USER_INTERESTS : preferred_in
    USERS ||--o{ RATINGS : writes
    BOOKS ||--o{ RATINGS : receives
    USERS ||--o{ READING_LISTS : owns
    READING_LISTS ||--o{ READING_LIST_ITEMS : contains
    BOOKS ||--o{ READING_LIST_ITEMS : saved_in
    USERS ||--o{ READING_HISTORY : tracks
    BOOKS ||--o{ READING_HISTORY : tracked_in
    USERS ||--o{ RECOMMENDATION_LOGS : receives
    BOOKS ||--o{ RECOMMENDATION_LOGS : recommended_in
    BOOKS ||--o{ BOOK_AUTHORS : written_by
    AUTHORS ||--o{ BOOK_AUTHORS : writes
    BOOKS ||--o{ BOOK_CATEGORIES : belongs_to
    CATEGORIES ||--o{ BOOK_CATEGORIES : classifies
    BOOKS ||--o{ API_IMPORT_LOGS : imported_as
    USERS ||--o{ API_IMPORT_LOGS : triggered_by

    USERS {
        bigint user_id PK
        varchar username UK
        varchar email UK
        varchar password
        varchar role
        boolean is_active
        datetime date_joined
    }
    USER_PROFILES {
        bigint profile_id PK
        bigint user_id FK,UK
        varchar full_name
        varchar profile_image
        varchar preferred_language
        text bio
    }
    AUTHORS {
        bigint author_id PK
        varchar author_name
        text biography
        integer birth_year
    }
    CATEGORIES {
        bigint category_id PK
        varchar category_name UK
        varchar slug UK
        text description
    }
    BOOKS {
        bigint book_id PK
        varchar title
        text description
        varchar isbn UK
        varchar publisher
        integer publication_year
        varchar language
        varchar cover_image_url
        varchar external_reading_url
        varchar pdf_file
        varchar source
        datetime created_at
        datetime updated_at
    }
    BOOK_AUTHORS {
        bigint id PK
        bigint book_id FK
        bigint author_id FK
        integer author_order
    }
    BOOK_CATEGORIES {
        bigint id PK
        bigint book_id FK
        bigint category_id FK
    }
    USER_INTERESTS {
        bigint interest_id PK
        bigint user_id FK
        bigint category_id FK
        decimal preference_weight
    }
    RATINGS {
        bigint rating_id PK
        bigint user_id FK
        bigint book_id FK
        integer rating
        text review_text
        boolean is_approved
        datetime created_at
        datetime updated_at
    }
    READING_LISTS {
        bigint list_id PK
        bigint user_id FK
        varchar list_name
        datetime created_at
    }
    READING_LIST_ITEMS {
        bigint item_id PK
        bigint list_id FK
        bigint book_id FK
        datetime added_at
    }
    READING_HISTORY {
        bigint history_id PK
        bigint user_id FK
        bigint book_id FK
        varchar status
        integer progress_percentage
        datetime started_at
        datetime completed_at
        datetime last_accessed
    }
    RECOMMENDATION_LOGS {
        bigint recommendation_id PK
        bigint user_id FK
        bigint book_id FK
        decimal content_score
        decimal collaborative_score
        decimal recommendation_score
        text recommendation_reason
        datetime generated_at
    }
    API_IMPORT_LOGS {
        bigint import_id PK
        varchar provider
        varchar external_identifier
        bigint book_id FK
        bigint imported_by FK
        varchar status
        datetime imported_at
        text error_message
    }
```

---

## 2. Entity & Relationship Cardinality Summary

| Relationship | Entities | Cardinality | Implementation | Deletion Policy |
|---|---|---|---|---|
| User Profile | `USERS` — `USER_PROFILES` | `1 : 1` | `user_id` UNIQUE FK on `user_profiles` | `ON DELETE CASCADE` |
| Book Authorship | `BOOKS` — `AUTHORS` | `M : N` | Junction table `book_authors` with UNIQUE `(book_id, author_id)` | `ON DELETE CASCADE` |
| Book Classification | `BOOKS` — `CATEGORIES` | `M : N` | Junction table `book_categories` with UNIQUE `(book_id, category_id)` | `ON DELETE CASCADE` |
| User Interests | `USERS` — `CATEGORIES` | `M : N` | Associative entity `user_interests` with UNIQUE `(user_id, category_id)` | `ON DELETE CASCADE` |
| Book Ratings/Reviews | `USERS` — `BOOKS` | `M : N` (max 1 per pair) | Associative entity `ratings` with UNIQUE `(user_id, book_id)` | `ON DELETE CASCADE` |
| Reading Lists | `USERS` — `READING_LISTS` | `1 : N` | `user_id` FK on `reading_lists` with UNIQUE `(user_id, list_name)` | `ON DELETE CASCADE` |
| Saved List Items | `READING_LISTS` — `BOOKS` | `M : N` | Junction table `reading_list_items` with UNIQUE `(list_id, book_id)` | `ON DELETE CASCADE` |
| Reading Progress | `USERS` — `BOOKS` | `M : N` (1 state per pair) | Associative entity `reading_history` with UNIQUE `(user_id, book_id)` | `ON DELETE CASCADE` |
| Recommendation Audit | `USERS` — `BOOKS` | `M : N` (logged over time) | `recommendation_logs` with `user_id` and `book_id` FKs | `ON DELETE CASCADE` |
| External API Audit | `BOOKS` / `USERS` — `API_IMPORT_LOGS` | `1 : N` (optional) | Nullable FKs `book_id`, `imported_by` | `ON DELETE SET NULL` |

---

## 3. Structural Verification Against Requirements
- **One user → multiple ratings:** Verified via `USERS (1) ──< (N) RATINGS`.
- **One book ↔ multiple authors:** Verified via `BOOKS (M) ── BOOK_AUTHORS ── (N) AUTHORS`.
- **Users → multiple reading lists:** Verified via `USERS (1) ──< (N) READING_LISTS`.
- **One book ↔ multiple categories:** Verified via `BOOKS (M) ── BOOK_CATEGORIES ── (N) CATEGORIES`.
