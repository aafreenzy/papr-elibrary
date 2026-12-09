from django.conf import settings
from django.db.models import Avg, Count, Q
from django.shortcuts import render

from core.decorators import admin_required
from library.models import Book
from .engine import ContentBasedRecommender, HybridRecommender, build_reader_dna, recommend_from_seeds
from .evaluation import RecommenderEvaluator
from .models import RecommendationLog


def for_you_view(request):
    """Display personalized recommendations (logged-in) or Instant Taste Matcher (guest/all visitors)."""
    all_books = list(
        Book.objects.filter(is_personal=False)
        .annotate(
            avg_rating=Avg('ratings__rating', filter=Q(ratings__is_approved=True)),
            rating_count=Count('ratings', filter=Q(ratings__is_approved=True), distinct=True),
        )
        .prefetch_related('authors', 'categories')
        .order_by('-avg_rating', 'title')
    )
    selected_seed_ids = [int(x) for x in request.GET.getlist('seed') if str(x).isdigit()]

    if request.user.is_authenticated and not selected_seed_ids:
        should_log = request.GET.get('refresh') == '1' or not RecommendationLog.objects.filter(user=request.user).exists()
        recommender = HybridRecommender()
        recommendations = recommender.recommend_for_user(
            user=request.user,
            top_n=12,
            persist_logs=should_log,
        )
        reader_dna = build_reader_dna(request.user)
        mode = 'personalized'
    else:
        if not selected_seed_ids and all_books:
            # Pre-select 2 popular books as an instant live preview when a guest visits
            selected_seed_ids = [b.book_id for b in all_books[:2]]
        recommendations = recommend_from_seeds(selected_seed_ids, top_n=12)
        reader_dna = build_reader_dna(request.user) if request.user.is_authenticated else None
        mode = 'taste_matcher'

    return render(request, 'recommendations/for_you.html', {
        'recommendations': recommendations,
        'all_books': all_books[:36],
        'selected_seed_ids': selected_seed_ids,
        'reader_dna': reader_dna,
        'mode': mode,
        'content_weight': getattr(settings, 'REC_WEIGHT_CONTENT', 0.60),
        'collaborative_weight': getattr(settings, 'REC_WEIGHT_COLLABORATIVE', 0.40),
    })


def book_matcher_view(request):
    """'If You Liked X, Read Y' interactive book similarity explorer."""
    all_books = list(
        Book.objects.filter(is_personal=False)
        .prefetch_related('authors', 'categories')
        .order_by('title')
    )
    selected_id_raw = request.GET.get('book')
    selected_book = None
    if selected_id_raw and selected_id_raw.isdigit():
        selected_book = next((b for b in all_books if b.book_id == int(selected_id_raw)), None)
    if selected_book is None and all_books:
        selected_book = all_books[0]

    matches = []
    if selected_book is not None:
        cb = ContentBasedRecommender(all_books)
        raw_matches = cb.similar_books(selected_book.book_id, top_n=9)
        target_cats = {c.category_name for c in selected_book.categories.all()}
        for book, sim_score in raw_matches:
            shared_cats = [c.category_name for c in book.categories.all() if c.category_name in target_cats]
            matches.append({
                'book': book,
                'match_pct': max(1, min(99, round(sim_score * 100))),
                'shared_cats': shared_cats,
            })

    return render(request, 'recommendations/matcher.html', {
        'all_books': all_books,
        'selected_book': selected_book,
        'matches': matches,
    })


@admin_required
def evaluation_view(request):
    """Run and display reproducible offline recommendation quality metrics."""
    try:
        k = max(1, min(20, int(request.GET.get('k', 5))))
    except ValueError:
        k = 5
    report = RecommenderEvaluator(k=k).evaluate()
    return render(request, 'recommendations/evaluation.html', {'report': report})
