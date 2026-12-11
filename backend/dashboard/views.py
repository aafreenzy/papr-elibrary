from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.decorators import admin_required
from library.models import APIImportLog, Author, Book, Category
from reading.models import ReadingHistory, ReadingList, ReadingListItem
from recommendations.engine import HybridRecommender, build_reader_dna
from reviews.models import Rating

User = get_user_model()


@login_required
def user_dashboard(request):
    """Stage 20: Dynamic database-driven reader dashboard."""
    user = request.user
    histories = (
        ReadingHistory.objects.filter(user=user)
        .select_related('book')
        .prefetch_related('book__authors')
        .order_by('-last_accessed')
    )
    recently_accessed = histories[:4]
    currently_reading = histories.filter(status=ReadingHistory.Status.CURRENTLY_READING)[:4]
    completed_books = histories.filter(status=ReadingHistory.Status.COMPLETED)[:4]

    saved_items = (
        ReadingListItem.objects.filter(reading_list__user=user)
        .select_related('book', 'reading_list')
        .prefetch_related('book__authors')
        .order_by('-added_at')[:6]
    )

    top_rated_books = (
        Book.objects.filter(is_available=True, is_personal=False)
        .prefetch_related('authors')
        .annotate(
            avg_rating=Avg('ratings__rating', filter=Q(ratings__is_approved=True)),
            rating_count=Count('ratings', filter=Q(ratings__is_approved=True), distinct=True),
        )
        .filter(rating_count__gt=0)
        .order_by('-avg_rating', '-rating_count', 'title')[:4]
    )

    recommendations = HybridRecommender().recommend_for_user(user=user, top_n=4, persist_logs=False)

    user_ratings_agg = Rating.objects.filter(user=user).aggregate(
        total=Count('rating_id'),
        avg=Avg('rating'),
    )
    from django.utils import timezone
    from datetime import timedelta
    from accounts.models import UserProfile

    profile, _ = UserProfile.objects.get_or_create(user=user)
    annual_goal = profile.annual_reading_goal or 12
    current_year = timezone.now().year
    completed_this_year = histories.filter(
        status=ReadingHistory.Status.COMPLETED,
        completed_at__year=current_year,
    ).count()
    completed_total = histories.filter(status=ReadingHistory.Status.COMPLETED).count()
    goal_count = completed_this_year if completed_this_year > 0 else completed_total
    goal_progress_pct = min(100, round((goal_count / annual_goal) * 100)) if annual_goal else 0

    activity_dates = {
        dt.astimezone(timezone.get_current_timezone()).date()
        for dt in histories.values_list('last_accessed', flat=True) if dt
    }
    streak_days = 0
    check_day = timezone.localdate()
    if check_day not in activity_dates and (check_day - timedelta(days=1)) in activity_dates:
        check_day = check_day - timedelta(days=1)
    while check_day in activity_dates:
        streak_days += 1
        check_day -= timedelta(days=1)

    personal_uploads_count = Book.objects.filter(is_personal=True, uploaded_by=user).count()
    quick_log_books = Book.objects.filter(is_available=True, is_personal=False).order_by('title').values('book_id', 'title')[:100]
    reader_dna = build_reader_dna(user)

    stats = {
        'lists_count': ReadingList.objects.filter(user=user).count(),
        'saved_books_count': ReadingListItem.objects.filter(reading_list__user=user).values('book_id').distinct().count(),
        'currently_reading_count': histories.filter(status=ReadingHistory.Status.CURRENTLY_READING).count(),
        'completed_count': completed_total,
        'ratings_count': user_ratings_agg['total'] or 0,
        'avg_rating_given': round(user_ratings_agg['avg'], 2) if user_ratings_agg['avg'] is not None else None,
        'annual_goal': annual_goal,
        'goal_count': goal_count,
        'goal_progress_pct': goal_progress_pct,
        'streak_days': streak_days,
        'personal_uploads_count': personal_uploads_count,
    }

    return render(request, 'dashboard/user_dashboard.html', {
        'stats': stats,
        'recently_accessed': recently_accessed,
        'currently_reading': currently_reading,
        'completed_books': completed_books,
        'saved_items': saved_items,
        'top_rated_books': top_rated_books,
        'recommendations': recommendations,
        'quick_log_books': quick_log_books,
        'reader_dna': reader_dna,
    })


@admin_required
def admin_dashboard(request):
    """Stage 21: Restricted administrative analytics dashboard with Chart.js data."""
    total_users = User.objects.count()
    total_books = Book.objects.count()
    total_authors = Author.objects.count()
    total_categories = Category.objects.count()
    total_ratings = Rating.objects.count()

    pdf_uploads_count = Book.objects.exclude(pdf_file='').exclude(pdf_file__isnull=True).count()
    external_links_count = Book.objects.exclude(external_reading_url='').count()
    api_imported_books_count = Book.objects.exclude(source=Book.Source.MANUAL).count()

    popular_books = (
        Book.objects.annotate(
            rating_count=Count('ratings', filter=Q(ratings__is_approved=True), distinct=True),
            avg_rating=Avg('ratings__rating', filter=Q(ratings__is_approved=True)),
            reader_count=Count('reader_histories', distinct=True),
        )
        .order_by('-rating_count', '-reader_count', '-avg_rating')[:6]
    )

    active_users = (
        User.objects.annotate(
            rating_count=Count('ratings', distinct=True),
            history_count=Count('reading_history', distinct=True),
        )
        .order_by('-rating_count', '-history_count', 'username')[:6]
    )

    recent_imports = APIImportLog.objects.select_related('book', 'imported_by').order_by('-imported_at')[:8]

    category_stats = list(
        Category.objects.annotate(book_count=Count('books'))
        .order_by('-book_count', 'category_name')
        .values('category_name', 'book_count')[:10]
    )
    reading_status_stats = {
        'Not Started': ReadingHistory.objects.filter(status=ReadingHistory.Status.NOT_STARTED).count(),
        'Currently Reading': ReadingHistory.objects.filter(status=ReadingHistory.Status.CURRENTLY_READING).count(),
        'Completed': ReadingHistory.objects.filter(status=ReadingHistory.Status.COMPLETED).count(),
    }

    chart_data = {
        'category_labels': [c['category_name'] for c in category_stats],
        'category_counts': [c['book_count'] for c in category_stats],
        'status_labels': list(reading_status_stats.keys()),
        'status_counts': list(reading_status_stats.values()),
    }

    return render(request, 'dashboard/admin_dashboard.html', {
        'totals': {
            'users': total_users,
            'books': total_books,
            'authors': total_authors,
            'categories': total_categories,
            'ratings': total_ratings,
            'pdfs': pdf_uploads_count,
            'external_links': external_links_count,
            'api_imported': api_imported_books_count,
        },
        'popular_books': popular_books,
        'active_users': active_users,
        'recent_imports': recent_imports,
        'chart_data': chart_data,
    })


@admin_required
def manage_users_view(request):
    """Administrator user directory and account status management."""
    users = (
        User.objects.select_related('profile')
        .annotate(
            rating_count=Count('ratings', distinct=True),
            history_count=Count('reading_history', distinct=True),
        )
        .order_by('-date_joined')
    )
    return render(request, 'dashboard/manage_users.html', {'users_list': users})


@admin_required
@require_POST
def toggle_user_active(request, user_id):
    target_user = get_object_or_404(User, user_id=user_id)
    if target_user.user_id == request.user.user_id:
        messages.error(request, 'You cannot deactivate your own active administrator account.')
        return redirect('dashboard:manage_users')
    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=['is_active'])
    state = 'activated' if target_user.is_active else 'deactivated'
    messages.success(request, f'Account "{target_user.username}" has been {state}.')
    return redirect('dashboard:manage_users')
