from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from library.models import Book
from .forms import ReadingListForm, ReadingProgressForm
from .models import BookHighlight, ReadingHistory, ReadingList, ReadingListItem


@login_required
def reading_lists_view(request):
    """View personal reading lists and create new custom lists."""
    if request.method == 'POST':
        form = ReadingListForm(request.POST, user=request.user)
        if form.is_valid():
            rlist = form.save(commit=False)
            rlist.user = request.user
            rlist.save()
            messages.success(request, f'Created reading list "{rlist.list_name}".')
            return redirect('reading:lists')
    else:
        form = ReadingListForm(user=request.user)

    lists = (
        ReadingList.objects.filter(user=request.user)
        .prefetch_related('items__book__authors')
        .order_by('list_name')
    )
    return render(request, 'reading/lists.html', {'lists': lists, 'form': form})


@login_required
@require_POST
def rename_reading_list(request, list_id):
    """Rename a reading list owned by the current user."""
    rlist = get_object_or_404(ReadingList, list_id=list_id, user=request.user)
    form = ReadingListForm(request.POST, instance=rlist, user=request.user)
    if form.is_valid():
        form.save()
        messages.success(request, f'Renamed list to "{rlist.list_name}".')
    else:
        for err in form.errors.values():
            messages.error(request, err[0])
    return redirect('reading:lists')


@login_required
@require_POST
def delete_reading_list(request, list_id):
    """Delete a reading list owned by the current user."""
    rlist = get_object_or_404(ReadingList, list_id=list_id, user=request.user)
    name = rlist.list_name
    rlist.delete()
    messages.success(request, f'Deleted reading list "{name}".')
    return redirect('reading:lists')


@login_required
@require_POST
def add_to_reading_list(request, book_id):
    """Add a book to a user's reading list, preventing duplicates."""
    book = get_object_or_404(Book, book_id=book_id)
    list_id = request.POST.get('list_id')
    if list_id:
        if not str(list_id).isdigit():
            messages.error(request, 'Invalid reading list.')
            return redirect('library:book_detail', book_id=book.book_id)
        rlist = get_object_or_404(ReadingList, list_id=int(list_id), user=request.user)
    else:
        rlist, _ = ReadingList.objects.get_or_create(user=request.user, list_name='My Favorites')

    try:
        with transaction.atomic():
            _, created = ReadingListItem.objects.get_or_create(reading_list=rlist, book=book)
        if created:
            messages.success(request, f'Added "{book.title}" to "{rlist.list_name}".')
        else:
            messages.info(request, f'"{book.title}" is already in "{rlist.list_name}".')
    except IntegrityError:
        messages.info(request, f'"{book.title}" is already in "{rlist.list_name}".')

    return redirect('library:book_detail', book_id=book.book_id)


@login_required
@require_POST
def remove_from_reading_list(request, list_id, book_id):
    """Remove a book from a reading list owned by the current user."""
    rlist = get_object_or_404(ReadingList, list_id=list_id, user=request.user)
    deleted, _ = ReadingListItem.objects.filter(reading_list=rlist, book_id=book_id).delete()
    if deleted:
        messages.success(request, f'Removed book from "{rlist.list_name}".')
    return redirect(request.POST.get('next') or 'reading:lists')


@login_required
def reading_history_view(request):
    """Display and filter the user's reading history and progress."""
    status_filter = (request.GET.get('status') or '').strip()
    qs = (
        ReadingHistory.objects.filter(user=request.user)
        .select_related('book')
        .prefetch_related('book__authors')
        .order_by('-last_accessed')
    )
    if status_filter in dict(ReadingHistory.Status.choices):
        qs = qs.filter(status=status_filter)

    return render(request, 'reading/history.html', {
        'histories': qs,
        'status_filter': status_filter,
        'status_choices': ReadingHistory.Status.choices,
    })


@login_required
@require_POST
def update_reading_progress(request, book_id):
    """Create or update reading status and progress (0-100%) for the logged-in user."""
    book = get_object_or_404(Book, book_id=book_id)
    instance = ReadingHistory.objects.filter(user=request.user, book=book).first()
    form = ReadingProgressForm(request.POST, instance=instance)
    if form.is_valid():
        with transaction.atomic():
            history = form.save(commit=False)
            history.user = request.user
            history.book = book
            history.save()
        messages.success(
            request,
            f'Reading progress updated: {history.get_status_display()} ({history.progress_percentage}%).',
        )
    else:
        for errs in form.errors.values():
            messages.error(request, errs[0])

    # BUG FIX: original ternary passed book_id kwarg even when next_url was a full path string
    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('library:book_detail', book_id=book.book_id)


@login_required
@require_POST
def quick_log_read(request):
    """Quick-Log Modal endpoint: mark a book as Already Read (100%) with optional star rating & review."""
    from django.utils import timezone
    from reviews.models import Rating

    book_id = request.POST.get('book_id')
    if not book_id:
        messages.error(request, 'Please select a book to log.')
        return redirect(request.POST.get('next') or 'dashboard:user_dashboard')

    book = get_object_or_404(Book, book_id=book_id)
    if book.is_personal and book.uploaded_by_id != request.user.user_id:
        messages.error(request, 'You cannot log a private book belonging to another user.')
        return redirect('dashboard:user_dashboard')

    rating_val = request.POST.get('rating', '').strip()
    review_text = (request.POST.get('review_text') or '').strip()

    with transaction.atomic():
        history, _ = ReadingHistory.objects.get_or_create(user=request.user, book=book)
        history.status = ReadingHistory.Status.COMPLETED
        history.progress_percentage = 100
        if not history.completed_at:
            history.completed_at = timezone.now()
        history.save()

        if rating_val.isdigit() and 1 <= int(rating_val) <= 5:
            Rating.objects.update_or_create(
                user=request.user,
                book=book,
                defaults={
                    'rating': int(rating_val),
                    'review_text': review_text,
                    'is_approved': True,
                },
            )

    messages.success(request, f'Logged "{book.title}" as finished!')
    return redirect(request.POST.get('next') or 'dashboard:user_dashboard')


@login_required
def highlights_moodboard_view(request):
    """Display the user's saved quotes, highlights, and visual book mood board."""
    mood_filter = (request.GET.get('mood') or '').strip()
    book_filter = (request.GET.get('book') or '').strip()

    highlights_qs = (
        BookHighlight.objects.filter(user=request.user)
        .select_related('book')
        .prefetch_related('book__authors')
    )
    if mood_filter:
        highlights_qs = highlights_qs.filter(mood_tag__iexact=mood_filter)
    if book_filter and book_filter.isdigit():
        highlights_qs = highlights_qs.filter(book_id=int(book_filter))

    all_moods = (
        BookHighlight.objects.filter(user=request.user)
        .exclude(mood_tag='')
        .values_list('mood_tag', flat=True)
        .distinct()
        .order_by('mood_tag')
    )
    user_books = Book.objects.filter(is_available=True).order_by('title')[:80]

    return render(request, 'reading/highlights.html', {
        'highlights': highlights_qs,
        'all_moods': all_moods,
        'user_books': user_books,
        'mood_filter': mood_filter,
        'book_filter': book_filter,
        'color_choices': BookHighlight.Color.choices,
    })


@login_required
@require_POST
def add_highlight_view(request, book_id):
    """Save a quote, highlight, or mood-board snippet for a book."""
    from django.http import Http404

    book = get_object_or_404(Book, book_id=book_id)
    if book.is_personal and book.uploaded_by_id != request.user.user_id:
        raise Http404('This personal book is private to its owner.')

    quote_text = (request.POST.get('quote_text') or '').strip()
    note = (request.POST.get('note') or '').strip()
    mood_tag = (request.POST.get('mood_tag') or '').strip()[:40]
    color = (request.POST.get('color') or BookHighlight.Color.AMBER).strip()
    if color not in {c[0] for c in BookHighlight.Color.choices}:
        color = BookHighlight.Color.AMBER

    page_raw = (request.POST.get('page_number') or '').strip()
    page_number = int(page_raw) if page_raw.isdigit() and int(page_raw) > 0 else None

    if not quote_text:
        messages.warning(request, 'Please enter a quote or highlight before saving.')
    else:
        BookHighlight.objects.create(
            user=request.user,
            book=book,
            quote_text=quote_text,
            note=note,
            page_number=page_number,
            color=color,
            mood_tag=mood_tag,
        )
        messages.success(request, f'Saved highlight from "{book.title}" to your Mood Board.')

    return redirect(request.POST.get('next') or 'reading:highlights')


@login_required
@require_POST
def delete_highlight_view(request, highlight_id):
    """Delete a saved highlight owned by the current user."""
    hl = get_object_or_404(BookHighlight, highlight_id=highlight_id, user=request.user)
    hl.delete()
    messages.info(request, 'Removed highlight from your Mood Board.')
    return redirect(request.POST.get('next') or 'reading:highlights')
