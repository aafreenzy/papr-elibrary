from django.db import connection
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import render

from library.models import Book, Category
from recommendations.engine import HybridRecommender


def _get_db_info():
    """Return active database vendor and version string."""
    vendor = connection.vendor
    try:
        with connection.cursor() as cursor:
            if vendor == 'sqlite':
                cursor.execute('SELECT sqlite_version()')
                version = f'SQLite {cursor.fetchone()[0]}'
            elif vendor == 'postgresql':
                cursor.execute('SELECT version()')
                version = f'PostgreSQL {cursor.fetchone()[0].split()[1]}'
            else:
                cursor.execute('SELECT VERSION()')
                version = f'MySQL {cursor.fetchone()[0]}'
    except Exception:
        version = vendor.capitalize()
    return vendor, version


def landing(request):
    """Editorial home page displaying personalized or top-rated books and browsable categories."""
    featured_books = []
    if request.user.is_authenticated:
        recs = HybridRecommender().recommend_for_user(request.user, top_n=4, persist_logs=False)
        featured_books = [r.book for r in recs]

    if not featured_books:
        featured_books = list(
            Book.objects.filter(is_available=True, is_personal=False)
            .prefetch_related('authors', 'categories')
            .annotate(
                avg_rating=Avg('ratings__rating', filter=Q(ratings__is_approved=True)),
                rating_count=Count('ratings', filter=Q(ratings__is_approved=True), distinct=True),
            )
            .order_by('-avg_rating', '-rating_count', '-created_at')[:4]
        )

    categories = (
        Category.objects.annotate(book_count=Count('books'))
        .filter(book_count__gt=0)
        .order_by('-book_count', 'category_name')[:8]
    )

    # Preserve graceful DB outage handling for health/resilience tests
    db_status = 'Available'
    try:
        _get_db_info()
    except Exception:
        db_status = 'Unavailable'

    return render(request, 'landing.html', {
        'featured_books': featured_books,
        'categories': categories,
        'db_version': db_status,
    })


def health_check(request):
    """Lightweight health endpoint verifying Django + Database connection."""
    vendor, db_version = _get_db_info()
    with connection.cursor() as cursor:
        if vendor == 'sqlite':
            cursor.execute('PRAGMA foreign_keys')
            fk_enabled = bool(cursor.fetchone()[0])
        else:
            fk_enabled = True
    return JsonResponse({
        'status': 'ok',
        'vendor': vendor,
        'version': db_version,
        'foreign_keys_enabled': fk_enabled,
    })
