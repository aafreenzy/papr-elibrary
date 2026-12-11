from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.decorators import admin_required
from library.models import Book
from .forms import RatingForm
from .models import Rating


@login_required
@require_POST
def submit_or_update_rating(request, book_id):
    """Create or update the logged-in user's single rating & review for a book."""
    book = get_object_or_404(Book, book_id=book_id)
    existing = Rating.objects.filter(user=request.user, book=book).first()
    form = RatingForm(request.POST, instance=existing)
    if form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.user = request.user
            obj.book = book
            obj.is_approved = True
            obj.save()
        messages.success(request, 'Your rating and review have been saved.')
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
def delete_rating(request, rating_id):
    """Allow a user to delete only their own rating/review."""
    rating = get_object_or_404(Rating, rating_id=rating_id, user=request.user)
    book_id = rating.book_id
    rating.delete()
    messages.success(request, 'Your review has been deleted.')
    next_url = request.POST.get('next')
    if next_url:
        return redirect(next_url)
    return redirect('library:book_detail', book_id=book_id)


@login_required
def my_reviews_view(request):
    """Display all ratings and reviews submitted by the current user."""
    reviews = (
        Rating.objects.filter(user=request.user)
        .select_related('book')
        .prefetch_related('book__authors')
        .order_by('-updated_at')
    )
    return render(request, 'reviews/my_reviews.html', {'reviews': reviews})


@admin_required
def moderate_reviews_view(request):
    """Administrator review moderation queue."""
    if request.method == 'POST':
        rating_id = request.POST.get('rating_id')
        action = request.POST.get('action')
        rating = get_object_or_404(Rating, rating_id=rating_id)
        if action == 'toggle':
            rating.is_approved = not rating.is_approved
            rating.save(update_fields=['is_approved', 'updated_at'])
            messages.success(request, f'Updated review visibility for "{rating.book.title}".')
        elif action == 'delete':
            rating.delete()
            messages.success(request, 'Review deleted by administrator.')
        return redirect('reviews:moderate')

    reviews = Rating.objects.select_related('user', 'book').order_by('-updated_at')[:50]
    return render(request, 'reviews/moderate.html', {'reviews': reviews})
