# User & Administrator Manual

## 1. For Readers
1. **Register & Sign In:** Click **Create Account** on the top navigation bar, enter a unique username, email, and strong password (≥ 8 characters).
2. **Set Reading Interests:** Go to **Profile & Interests** to update your full name, preferred language, bio, avatar, and favorite categories (used for personalized recommendations).
3. **Explore & Search Books:** Open **Explore Books** to browse the catalogue, search by title/author/ISBN/keyword, filter by category, language, or format (PDF / External Link), and sort by rating, newest, title, or publication year.
4. **Import Books from Open Library:** Click **Import Book**, search Open Library by Title, Author, or ISBN, and click **Import into Database** to save metadata into the library.
5. **Read Books:** On any book detail page, authenticated users can **Read PDF in Browser** / **Download PDF** (when a PDF is uploaded) or open the **External Reading Link**.
6. **Personal Reading Lists:** Save books from any book detail page, or visit **Reading Lists** to create custom lists, rename them, and remove items.
7. **Track Reading Progress:** Update status (`Not Started`, `Currently Reading`, `Completed`) and progress (`0–100%`) from the book detail page or **History**.
8. **Rate & Review:** Submit a 1–5 star rating and review on any book page; edit or delete your review anytime from the book page or **My Reviews**.
9. **Personalized Recommendations:** Visit **Recommendations** or **Dashboard** to view your Top-N hybrid recommendations along with the exact explanation for why each book was recommended.

---

## 2. For Administrators
1. **Admin Analytics Dashboard:** Open **Admin → Analytics Dashboard** to view live database totals, Chart.js category/status charts, most popular books, active users, and recent API imports.
2. **Manage Books:** Open **Admin → Manage Books** or **Add Book** to create, edit, or delete books, link multiple authors/categories, or attach external reading links.
3. **Upload PDFs:** Use **Admin → Upload PDF** (or the book edit form) to attach verified `.pdf` files (up to 15 MB). Non-PDF and oversized files are rejected automatically.
4. **Manage Authors & Categories:** Use **Admin → Authors & Categories** to add new authors and genres.
5. **Moderate Reviews & Manage Users:** Use **Admin → Moderate Reviews** to hide/approve/delete reviews, and **Admin → Manage Users** to activate or deactivate accounts.
6. **Offline Recs Evaluation:** Visit **Admin → Recs Evaluation** to inspect `Precision@K`, `Recall@K`, `F1@K`, `NDCG@K`, `Coverage`, and `Diversity`.
