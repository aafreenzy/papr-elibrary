# Master Test Case Matrix & Final Test Report

**Test Runner:** `python manage.py test tests -v 2`  
**Result:** **44 / 44 tests PASSED** (`0` failures, `0` errors)  
**SQL Validation Runner:** `python manage.py run_sql_validation` — **26 / 26 queries + triggers + views + ROLLBACK PASSED**

---

## Master Test Case Matrix (`TC01`–`TC30`)

| Test ID | Test Case | Module / Test Method | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| TC01 | User registration | `tests.test_accounts.AccountsAuthAndProfileTests.test_valid_registration_creates_user_profile_and_default_list` | Account, profile, default list created; password hashed | HTTP 302; `User`, `UserProfile`, `ReadingList` created | PASSED |
| TC02 | Duplicate registration | `tests.test_accounts.AccountsAuthAndProfileTests.test_duplicate_email_registration_rejected` | Duplicate email rejected | HTTP 200 form error; duplicate user not created | PASSED |
| TC03 | Valid login | `tests.test_accounts.AccountsAuthAndProfileTests.test_valid_login_and_logout` | Login succeeds & session set | HTTP 302; `_auth_user_id` in session | PASSED |
| TC04 | Invalid login | `tests.test_accounts.AccountsAuthAndProfileTests.test_incorrect_password_denied` | Access denied | HTTP 200; no session created | PASSED |
| TC05 | Unauthorized dashboard access | `tests.test_accounts.AccountsAuthAndProfileTests.test_anonymous_user_redirected_from_protected_pages` | Redirected to login / 403 for reader | 302 to `/accounts/login/` for anon; 403 for reader | PASSED |
| TC06 | Book API search | `tests.test_books.LibraryCatalogueAPIPDFTests.test_open_library_search_import_and_duplicate_prevention` | Metadata returned | HTTP 200; Open Library results rendered | PASSED |
| TC07 | API import | `tests.test_books.LibraryCatalogueAPIPDFTests.test_open_library_search_import_and_duplicate_prevention` | Book saved to DB | Book + Author + Category + `APIImportLog(success)` saved | PASSED |
| TC08 | Duplicate book import | `tests.test_books.LibraryCatalogueAPIPDFTests.test_open_library_search_import_and_duplicate_prevention` | Duplicate prevented | Existing book reused; `APIImportLog(duplicate)` recorded | PASSED |
| TC09 | API unavailable / timeout | `tests.test_books.LibraryCatalogueAPIPDFTests.test_open_library_timeout_graceful_fallback` | Graceful fallback | Warning rendered; `APIImportLog(failed)` logged; catalogue works | PASSED |
| TC10 | Catalogue search | `tests.test_books.LibraryCatalogueAPIPDFTests.test_catalogue_search_filters_sorting_and_pagination` | Matching books displayed | Title, author, ISBN, and empty/special queries handled | PASSED |
| TC11 | Genre filtering | `tests.test_books.LibraryCatalogueAPIPDFTests.test_catalogue_search_filters_sorting_and_pagination` | Correct books displayed | Category + language + sort filters return exact match | PASSED |
| TC12 | PDF upload | `tests.test_books.LibraryCatalogueAPIPDFTests.test_pdf_upload_validation_secure_access_and_cleanup` | Valid PDF stored | UUID PDF stored in `media/books/` and served `200 application/pdf` | PASSED |
| TC13 | Invalid file upload | `tests.test_books.LibraryCatalogueAPIPDFTests.test_pdf_upload_validation_secure_access_and_cleanup` & `test_oversized_pdf_rejected` | Non-PDF & oversized rejected | `.exe` and oversized PDFs rejected cleanly | PASSED |
| TC14 | Reading list addition | `tests.test_reading.ReadingListsAndHistoryTests.test_create_rename_add_duplicate_and_remove_reading_list` | Record created | `ReadingListItem` persisted | PASSED |
| TC15 | Duplicate reading list item | `tests.test_reading.ReadingListsAndHistoryTests.test_create_rename_add_duplicate_and_remove_reading_list` | Duplicate prevented | Count remained `1` | PASSED |
| TC16 | Rating submission | `tests.test_reviews.RatingsAndReviewsTests.test_submit_update_delete_and_average_rating` | Rating saved | `Rating` saved; average computed (`3.0`) | PASSED |
| TC17 | Invalid rating | `tests.test_reviews.RatingsAndReviewsTests.test_submit_update_delete_and_average_rating` & `test_database` | Rejected | Rating `6` rejected by form & DB `CHECK` constraint | PASSED |
| TC18 | Reading progress update | `tests.test_reading.ReadingListsAndHistoryTests.test_reading_history_transitions_and_validation` | Correct status & timestamps saved | `currently_reading` (45%) and `completed` (100%) persisted; `120%` rejected | PASSED |
| TC19 | Content-based recommendation | `tests.test_recommendations.RecommendationEngineTests.test_content_based_ranks_similar_book_higher` | Similar books ranked higher | TF-IDF cosine ranked DB book higher than fiction | PASSED |
| TC20 | Collaborative recommendation | `tests.test_recommendations.RecommendationEngineTests.test_collaborative_filtering_uses_similar_user_preferences` | Similar user patterns considered | Overlapping peer preference scored `b_db3 > b_fic` | PASSED |
| TC21 | Hybrid recommendation | `tests.test_recommendations.RecommendationEngineTests.test_hybrid_recommendation_excludes_completed_and_logs` | Combined ranking generated | Completed/rated books excluded; `RecommendationLog` saved | PASSED |
| TC22 | Cold-start user | `tests.test_recommendations.RecommendationEngineTests.test_cold_start_user_receives_interest_and_popularity_fallback` | Fallback recommendations | Popularity fallback & interest-driven fallback verified | PASSED |
| TC23 | User data isolation | `tests.test_reading`, `tests.test_reviews`, `tests.test_security` | Other user's data protected | Cross-user list/review edits return HTTP 404 | PASSED |
| TC24 | Admin book management | `tests.test_e2e.EndToEndWorkflowTests.test_complete_administrator_journey` & `test_admin_seed` | CRUD works | Create, edit, dashboard check, and delete verified | PASSED |
| TC25 | SQL join queries | `manage.py run_sql_validation` (`Q03, Q04, Q07, Q08, Q13, Q17, Q24`) | Correct results | All INNER, LEFT, RIGHT, SELF joins executed accurately | PASSED |
| TC26 | SQL aggregation | `manage.py run_sql_validation` (`Q06, Q11, Q12, Q14, Q19, Q20`) | Correct counts and averages | `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `GROUP BY`, `HAVING` verified | PASSED |
| TC27 | Database rollback | `tests.test_database.DatabaseTransactionAndFKTests.test_transaction_rollback_reverses_partial_writes` | Incomplete transaction reversed | Book count unchanged after exception | PASSED |
| TC28 | Database constraints | `tests.test_database` | Invalid records rejected | FK, UNIQUE, CHECK constraints all raised `IntegrityError` | PASSED |
| TC29 | Dashboard statistics | `tests.test_dashboards.DashboardTests.test_admin_dashboard_restricted_and_matches_sql_aggregates` | Match SQL aggregates | Totals matched direct `SELECT COUNT(*)` queries | PASSED |
| TC30 | Complete user workflow | `tests.test_e2e.EndToEndWorkflowTests.test_complete_user_journey_persists_across_logout_and_login` | End-to-end workflow passes | Register→Interests→Import→List→Rate→Progress→Recs→Logout→Login persisted | PASSED |
| TC31 | SQL injection & XSS defense | `tests.test_security.SecurityValidationAndPerformanceTests` | Parameterized & HTML-escaped | SQLi payloads harmless; `<script>` escaped as `&lt;script&gt;` | PASSED |
| TC32 | CSRF enforcement | `tests.test_security.SecurityValidationAndPerformanceTests.test_csrf_protection_enforced_on_state_changing_posts` | Missing CSRF token blocked | HTTP 403 returned | PASSED |
