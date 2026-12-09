# Stage 4: Relational Schema, Functional Dependencies & 3NF Normalization Analysis

## 1. Relational Schema Notation
Primary keys are **underlined/bolded (`PK`)**; foreign keys are marked `FK`.

1. `users(`**`user_id`**, `username` [UQ], `email` [UQ], `password`, `first_name`, `last_name`, `role`, `is_active`, `is_staff`, `is_superuser`, `date_joined`, `last_login)`
2. `user_profiles(`**`profile_id`**, `user_id` [FK, UQ], `full_name`, `profile_image`, `preferred_language`, `bio`, `updated_at)`
3. `authors(`**`author_id`**, `author_name`, `biography`, `birth_year)`
4. `categories(`**`category_id`**, `category_name` [UQ], `slug` [UQ], `description)`
5. `books(`**`book_id`**, `title`, `description`, `isbn` [UQ, NULL], `publisher`, `publication_year`, `language`, `page_count`, `cover_image_url`, `cover_image`, `external_reading_url`, `pdf_file`, `source`, `is_available`, `created_at`, `updated_at)`
6. `book_authors(`**`id`**, `book_id` [FK], `author_id` [FK], `author_order`) — `UNIQUE(book_id, author_id)`
7. `book_categories(`**`id`**, `book_id` [FK], `category_id` [FK]) — `UNIQUE(book_id, category_id)`
8. `user_interests(`**`interest_id`**, `user_id` [FK], `category_id` [FK], `preference_weight`) — `UNIQUE(user_id, category_id)`
9. `ratings(`**`rating_id`**, `user_id` [FK], `book_id` [FK], `rating`, `review_text`, `is_approved`, `created_at`, `updated_at`) — `UNIQUE(user_id, book_id)`, `CHECK(rating BETWEEN 1 AND 5)`
10. `reading_lists(`**`list_id`**, `user_id` [FK], `list_name`, `created_at`, `updated_at`) — `UNIQUE(user_id, list_name)`
11. `reading_list_items(`**`item_id`**, `list_id` [FK], `book_id` [FK], `added_at`) — `UNIQUE(list_id, book_id)`
12. `reading_history(`**`history_id`**, `user_id` [FK], `book_id` [FK], `status`, `progress_percentage`, `started_at`, `completed_at`, `last_accessed`) — `UNIQUE(user_id, book_id)`, `CHECK(progress_percentage BETWEEN 0 AND 100)`
13. `recommendation_logs(`**`recommendation_id`**, `user_id` [FK], `book_id` [FK], `content_score`, `collaborative_score`, `recommendation_score`, `recommendation_reason`, `generated_at`)
14. `api_import_logs(`**`import_id`**, `provider`, `external_identifier`, `book_id` [FK, NULL], `imported_by` [FK, NULL], `status`, `imported_at`, `error_message`)

---

## 2. Functional Dependencies (FDs)

- **Users:** `user_id -> {username, email, password, first_name, last_name, role, is_active, is_staff, is_superuser, date_joined, last_login}`; `username -> user_id`; `email -> user_id`
- **UserProfiles:** `profile_id -> {user_id, full_name, profile_image, preferred_language, bio, updated_at}`; `user_id -> profile_id`
- **Authors:** `author_id -> {author_name, biography, birth_year}`
- **Categories:** `category_id -> {category_name, slug, description}`; `category_name -> category_id`; `slug -> category_id`
- **Books:** `book_id -> {title, description, isbn, publisher, publication_year, language, page_count, cover_image_url, cover_image, external_reading_url, pdf_file, source, is_available, created_at, updated_at}`; `isbn -> book_id` (when `isbn IS NOT NULL`)
- **BookAuthors:** `id -> {book_id, author_id, author_order}`; `(book_id, author_id) -> author_order`
- **BookCategories:** `id -> {book_id, category_id}`
- **UserInterests:** `interest_id -> {user_id, category_id, preference_weight}`; `(user_id, category_id) -> preference_weight`
- **Ratings:** `rating_id -> {user_id, book_id, rating, review_text, is_approved, created_at, updated_at}`; `(user_id, book_id) -> {rating, review_text, is_approved, created_at, updated_at}`
- **ReadingLists:** `list_id -> {user_id, list_name, created_at, updated_at}`; `(user_id, list_name) -> list_id`
- **ReadingListItems:** `item_id -> {list_id, book_id, added_at}`; `(list_id, book_id) -> added_at`
- **ReadingHistory:** `history_id -> {user_id, book_id, status, progress_percentage, started_at, completed_at, last_accessed}`; `(user_id, book_id) -> {status, progress_percentage, started_at, completed_at, last_accessed}`
- **RecommendationLogs:** `recommendation_id -> {user_id, book_id, content_score, collaborative_score, recommendation_score, recommendation_reason, generated_at}`
- **APIImportLogs:** `import_id -> {provider, external_identifier, book_id, imported_by, status, imported_at, error_message}`

---

## 3. Normalization Analysis (1NF → 2NF → 3NF)

### First Normal Form (1NF)
- Every attribute across all 14 tables holds atomic values (no repeating groups, comma-separated author lists, or nested arrays).
- Multi-valued attributes (`authors` of a book, `categories` of a book, `preferred categories` of a user, `books` in a reading list) are factored out into dedicated tables (`book_authors`, `book_categories`, `user_interests`, `reading_list_items`).

### Second Normal Form (2NF)
- Every table is in 1NF and has a single-column surrogate primary key (`*_id` / `id`) plus enforced natural composite unique keys where applicable (`(book_id, author_id)`, `(user_id, book_id)`, `(list_id, book_id)`).
- In associative tables, non-key attributes depend on the **entire** composite candidate key:
  - `preference_weight` depends on `(user_id, category_id)`, not `user_id` or `category_id` alone.
  - `rating` and `review_text` depend on `(user_id, book_id)`.
  - `status` and `progress_percentage` depend on `(user_id, book_id)`.
- Therefore, no partial dependencies exist.

### Third Normal Form (3NF)
- No non-key attribute determines another non-key attribute (no transitive dependencies):
  - `books` does not store `author_name` or `author_biography` (which depend on `author_id` in `authors`).
  - `books` does not store `category_description` (which depends on `category_id` in `categories`).
  - `books` does not store derived `average_rating` or `rating_count` columns; those are computed dynamically via SQL `AVG()`/`COUNT()` or the `v_book_summary` database view, eliminating update anomalies.
  - `reading_list_items` stores `list_id` and `book_id`, not `user_id` (since `list_id -> user_id` is stored in `reading_lists`).
  - `users` stores core authentication/authorization columns (`username`, `email`, `role`), while optional descriptive profile data (`bio`, `preferred_language`, `profile_image`) lives in `user_profiles`.

### Documented Intentional Design Choices
- `recommendation_logs` stores `content_score`, `collaborative_score`, and `recommendation_score` as an immutable historical audit snapshot of the scores generated at `generated_at`, because algorithm weights and library state change over time.
- Active database engine note: Per user approval during Stage 3 (`"use sqlite no problem"`), SQLite 3 (`3.42.0`) with `PRAGMA foreign_keys = ON` is the active local engine while all DDL/models remain MySQL 8.x compatible.
