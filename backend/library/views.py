from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.decorators import admin_required
from reading.forms import ReadingProgressForm
from reading.models import ReadingHistory, ReadingList
from recommendations.engine import ContentBasedRecommender
from reviews.forms import RatingForm
from reviews.models import Rating
from .forms import (
    AuthorForm,
    BookForm,
    CategoryForm,
    OpenLibrarySearchForm,
    PDFUploadForm,
    PersonalPDFUploadForm,
)
from .models import APIImportLog, Author, Book, BookAuthor, BookCategory, Category
from .services import BookImportService, ExternalAPIError, OpenLibraryClient


def explore_books(request):
    """
    Catalogue & multi-filter search view (Stages 10 & 12).
    Queries MySQL/SQLite via parameterized ORM filters, aggregates, and pagination.
    """
    q = (request.GET.get('q') or '').strip()
    category_slug = (request.GET.get('category') or '').strip()
    language = (request.GET.get('language') or '').strip()
    access_type = (request.GET.get('access') or '').strip()
    sort_by = (request.GET.get('sort') or 'newest').strip()

    books_qs = (
        Book.objects.filter(is_available=True, is_personal=False)
        .prefetch_related('authors', 'categories')
        .annotate(
            avg_rating=Avg('ratings__rating', filter=Q(ratings__is_approved=True)),
            rating_count=Count('ratings', filter=Q(ratings__is_approved=True), distinct=True),
        )
    )

    if q:
        books_qs = books_qs.filter(
            Q(title__icontains=q)
            | Q(authors__author_name__icontains=q)
            | Q(categories__category_name__icontains=q)
            | Q(isbn__icontains=q)
            | Q(description__icontains=q)
        ).distinct()

    if category_slug:
        books_qs = books_qs.filter(categories__slug=category_slug)

    if language:
        books_qs = books_qs.filter(language__iexact=language)

    if access_type == 'pdf':
        books_qs = books_qs.exclude(pdf_file='').exclude(pdf_file__isnull=True)
    elif access_type == 'external':
        books_qs = books_qs.exclude(external_reading_url='')
    elif access_type == 'readable':
        books_qs = books_qs.filter(
            (~Q(pdf_file='') & Q(pdf_file__isnull=False)) | ~Q(external_reading_url='')
        )

    sort_map = {
        'newest': ('-created_at', 'title'),
        'title': ('title',),
        'year': ('-publication_year', 'title'),
        'rating': ('-avg_rating', '-rating_count', 'title'),
    }
    books_qs = books_qs.order_by(*sort_map.get(sort_by, ('-created_at', 'title')))

    paginator = Paginator(books_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = Category.objects.order_by('category_name')
    languages = (
        Book.objects.filter(is_available=True, is_personal=False)
        .exclude(language='')
        .values_list('language', flat=True)
        .distinct()
        .order_by('language')
    )

    return render(request, 'library/explore.html', {
        'page_obj': page_obj,
        'categories': categories,
        'languages': languages,
        'filters': {
            'q': q,
            'category': category_slug,
            'language': language,
            'access': access_type,
            'sort': sort_by,
        },
        'total_matches': paginator.count,
    })


def book_detail(request, book_id):
    """Detailed view for a single book with ratings distribution, reviews, and reader controls."""
    book = get_object_or_404(
        Book.objects.prefetch_related('authors', 'categories'),
        book_id=book_id,
    )
    if book.is_personal and (not request.user.is_authenticated or book.uploaded_by_id != request.user.user_id):
        raise Http404('This personal book is private to its owner.')
    approved_reviews = (
        Rating.objects.filter(book=book, is_approved=True)
        .select_related('user', 'user__profile')
        .order_by('-updated_at')
    )
    agg = approved_reviews.aggregate(avg=Avg('rating'), total=Count('rating_id'))
    avg_rating = round(agg['avg'], 2) if agg['avg'] is not None else None
    total_ratings = agg['total'] or 0

    star_counts_raw = approved_reviews.values('rating').annotate(cnt=Count('rating_id'))
    counts_map = {row['rating']: row['cnt'] for row in star_counts_raw}
    rating_distribution = []
    for star in range(5, 0, -1):
        cnt = counts_map.get(star, 0)
        pct = round((cnt / total_ratings) * 100) if total_ratings else 0
        rating_distribution.append({'star': star, 'count': cnt, 'percent': pct})

    user_lists = []
    user_history = None
    user_rating = None
    progress_form = None
    rating_form = None
    if request.user.is_authenticated:
        user_lists = ReadingList.objects.filter(user=request.user).order_by('list_name')
        user_history = ReadingHistory.objects.filter(user=request.user, book=book).first()
        user_rating = Rating.objects.filter(user=request.user, book=book).first()
        progress_form = ReadingProgressForm(instance=user_history)
        rating_form = RatingForm(instance=user_rating)

    all_books = list(Book.objects.filter(is_available=True, is_personal=False).prefetch_related('authors', 'categories'))
    similar_books = ContentBasedRecommender(all_books).similar_books(book.book_id, top_n=4) if not book.is_personal else []
    ml_predicted_rating = None
    if request.user.is_authenticated and not book.is_personal:
        from recommendations.engine import MLRatingPredictor
        ml_predicted_rating = MLRatingPredictor(all_books).predict_for_user(
            request.user,
            target_book_ids=[book.book_id],
        ).get(book.book_id)

    return render(request, 'library/book_detail.html', {
        'book': book,
        'approved_reviews': approved_reviews,
        'avg_rating': avg_rating,
        'total_ratings': total_ratings,
        'rating_distribution': rating_distribution,
        'user_lists': user_lists,
        'user_history': user_history,
        'user_rating': user_rating,
        'progress_form': progress_form,
        'rating_form': rating_form,
        'ml_predicted_rating': ml_predicted_rating,
        'similar_books': similar_books,
    })


@login_required
def download_book_pdf(request, book_id):
    """Securely streams or downloads an uploaded PDF for authenticated users."""
    book = get_object_or_404(Book, book_id=book_id)
    if book.is_personal and book.uploaded_by_id != request.user.user_id:
        raise Http404('This personal PDF is private to its owner.')
    if not book.is_available and not request.user.is_library_admin:
        raise Http404('Book is not currently available.')
    if not book.pdf_file:
        raise Http404('No PDF file is attached to this book.')

    media_root = Path(settings.MEDIA_ROOT).resolve()
    file_path = Path(book.pdf_file.path).resolve()
    if not file_path.is_relative_to(media_root) or not file_path.is_file():
        raise Http404('Requested PDF file could not be found.')

    # Record access in ReadingHistory
    history, created = ReadingHistory.objects.get_or_create(
        user=request.user,
        book=book,
        defaults={
            'status': ReadingHistory.Status.CURRENTLY_READING,
            'progress_percentage': 5,
            'started_at': timezone.now(),
        },
    )
    if not created:
        history.save()  # updates last_accessed

    inline = request.GET.get('inline') == '1'
    safe_name = f'{book.title[:60].strip() or "book"}.pdf'.replace('"', '')
    return FileResponse(
        open(file_path, 'rb'),
        content_type='application/pdf',
        as_attachment=not inline,
        filename=safe_name,
    )


@admin_required
def api_import_view(request):
    """Search Open Library API and import selected metadata into the relational database."""
    search_form = OpenLibrarySearchForm(request.GET or None)
    results = []
    num_found = 0
    cached = False
    api_error = ''
    page = 1
    try:
        page = max(1, int(request.GET.get('page', 1)))
    except ValueError:
        page = 1

    if request.method == 'POST':
        metadata = {
            'provider': request.POST.get('provider', Book.Source.OPEN_LIBRARY),
            'external_id': request.POST.get('external_id', ''),
            'title': request.POST.get('title', ''),
            'authors': [a.strip() for a in request.POST.get('authors', '').split('|') if a.strip()],
            'isbn': request.POST.get('isbn', ''),
            'publisher': request.POST.get('publisher', ''),
            'publication_year': request.POST.get('publication_year', ''),
            'language': request.POST.get('language', 'English'),
            'categories': [c.strip() for c in request.POST.get('categories', '').split('|') if c.strip()],
            'cover_image_url': request.POST.get('cover_image_url', ''),
            'external_reading_url': request.POST.get('external_reading_url', ''),
            'description': request.POST.get('description', ''),
        }
        client = OpenLibraryClient()
        if not metadata['description'] and metadata['external_id'].startswith('/works/'):
            metadata['description'] = client.fetch_work_description(metadata['external_id'])

        book, status = BookImportService.import_book(metadata, imported_by=request.user)
        if status == APIImportLog.Status.SUCCESS:
            messages.success(request, f'Imported "{book.title}" into the Digital Library.')
            return redirect('library:book_detail', book_id=book.book_id)
        elif status == APIImportLog.Status.DUPLICATE:
            messages.warning(request, f'"{book.title}" already exists in the catalogue (duplicate prevented).')
            return redirect('library:book_detail', book_id=book.book_id)
        else:
            messages.error(request, 'Failed to import the selected book.')

    elif search_form.is_valid():
        client = OpenLibraryClient()
        try:
            payload = client.search_books(
                query=search_form.cleaned_data['query'],
                search_type=search_form.cleaned_data['search_type'],
                page=page,
                limit=10,
            )
            results = payload['results']
            num_found = payload['num_found']
            cached = payload['cached']
        except ExternalAPIError as exc:
            api_error = str(exc)
            APIImportLog.objects.create(
                provider=Book.Source.OPEN_LIBRARY,
                external_identifier=search_form.cleaned_data['query'][:150],
                imported_by=request.user,
                status=APIImportLog.Status.FAILED,
                error_message=api_error,
            )

    recent_logs = APIImportLog.objects.select_related('book', 'imported_by').order_by('-imported_at')[:10]
    return render(request, 'library/api_import.html', {
        'form': search_form,
        'results': results,
        'num_found': num_found,
        'cached': cached,
        'api_error': api_error,
        'page': page,
        'recent_logs': recent_logs,
    })


@admin_required
def manage_books(request):
    """Administrator book catalogue management table."""
    q = (request.GET.get('q') or '').strip()
    books_qs = (
        Book.objects.prefetch_related('authors', 'categories')
        .annotate(rating_count=Count('ratings'))
        .order_by('-created_at')
    )
    if q:
        books_qs = books_qs.filter(Q(title__icontains=q) | Q(isbn__icontains=q))
    paginator = Paginator(books_qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'library/manage_books.html', {'page_obj': page_obj, 'q': q})


def _save_book_with_relations(form):
    """Shared transactional helper for saving Book, Authors, and Categories from BookForm."""
    with transaction.atomic():
        book = form.save()
        selected_authors = list(form.cleaned_data.get('authors') or [])
        extra_names = [
            name.strip()
            for name in (form.cleaned_data.get('new_authors') or '').split(',')
            if name.strip()
        ]
        for name in extra_names:
            author = Author.objects.filter(author_name__iexact=name[:200]).first()
            if not author:
                author = Author.objects.create(author_name=name[:200])
            if author not in selected_authors:
                selected_authors.append(author)

        BookAuthor.objects.filter(book=book).delete()
        for idx, author in enumerate(selected_authors, start=1):
            BookAuthor.objects.create(book=book, author=author, author_order=idx)

        selected_categories = list(form.cleaned_data.get('categories') or [])
        BookCategory.objects.filter(book=book).delete()
        for category in selected_categories:
            BookCategory.objects.create(book=book, category=category)

    return book


@admin_required
def book_create(request):
    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES)
        if form.is_valid():
            book = _save_book_with_relations(form)
            messages.success(request, f'Added "{book.title}" to the catalogue.')
            return redirect('library:manage_books')
    else:
        form = BookForm()
    return render(request, 'library/book_form.html', {'form': form, 'mode': 'Add'})


@admin_required
def book_edit(request, book_id):
    book = get_object_or_404(Book, book_id=book_id)
    old_pdf_path = book.pdf_file.path if book.pdf_file else None

    if request.method == 'POST':
        form = BookForm(request.POST, request.FILES, instance=book)
        if form.is_valid():
            updated_book = _save_book_with_relations(form)
            new_pdf_path = updated_book.pdf_file.path if updated_book.pdf_file else None
            if old_pdf_path and old_pdf_path != new_pdf_path and Path(old_pdf_path).is_file():
                try:
                    Path(old_pdf_path).unlink(missing_ok=True)
                except (PermissionError, OSError):
                    pass
            messages.success(request, f'Updated "{updated_book.title}".')
            return redirect('library:manage_books')
    else:
        form = BookForm(
            instance=book,
            initial={
                'authors': book.authors.all(),
                'categories': book.categories.all(),
            },
        )
    return render(request, 'library/book_form.html', {'form': form, 'book': book, 'mode': 'Edit'})


@admin_required
def book_delete(request, book_id):
    book = get_object_or_404(Book, book_id=book_id)
    if request.method == 'POST':
        title = book.title
        pdf_path = Path(book.pdf_file.path) if book.pdf_file else None
        cover_path = Path(book.cover_image.path) if book.cover_image else None
        book.delete()
        if pdf_path and pdf_path.is_file():
            try:
                pdf_path.unlink(missing_ok=True)
            except PermissionError:
                pass
        if cover_path and cover_path.is_file():
            try:
                cover_path.unlink(missing_ok=True)
            except PermissionError:
                pass
        messages.success(request, f'Deleted book "{title}" and cleaned up associated files.')
        return redirect('library:manage_books')
    return render(request, 'library/book_confirm_delete.html', {'book': book})


@admin_required
def upload_pdf_view(request):
    """Dedicated administrator PDF upload page."""
    if request.method == 'POST':
        form = PDFUploadForm(request.POST, request.FILES)
        if form.is_valid():
            book = form.cleaned_data['book']
            old_path = Path(book.pdf_file.path) if book.pdf_file else None
            book.pdf_file = form.cleaned_data['pdf_file']
            book.save()
            if old_path and old_path != Path(book.pdf_file.path) and old_path.is_file():
                old_path.unlink(missing_ok=True)
            messages.success(request, f'Uploaded PDF for "{book.title}".')
            return redirect('library:book_detail', book_id=book.book_id)
    else:
        initial = {}
        if request.GET.get('book'):
            initial['book'] = request.GET.get('book')
        form = PDFUploadForm(initial=initial)

    books_with_pdf = Book.objects.exclude(pdf_file='').exclude(pdf_file__isnull=True).order_by('-updated_at')[:15]
    return render(request, 'library/upload_pdf.html', {
        'form': form,
        'books_with_pdf': books_with_pdf,
    })


@admin_required
def manage_taxonomy(request):
    """Administrator page to create and view Authors and Categories."""
    author_form = AuthorForm(prefix='author')
    category_form = CategoryForm(prefix='category')

    if request.method == 'POST':
        if 'submit_author' in request.POST:
            author_form = AuthorForm(request.POST, prefix='author')
            if author_form.is_valid():
                author_form.save()
                messages.success(request, 'Author added successfully.')
                return redirect('library:manage_taxonomy')
        elif 'submit_category' in request.POST:
            category_form = CategoryForm(request.POST, prefix='category')
            if category_form.is_valid():
                category_form.save()
                messages.success(request, 'Category added successfully.')
                return redirect('library:manage_taxonomy')

    authors = Author.objects.annotate(book_count=Count('books')).order_by('author_name')
    categories = Category.objects.annotate(book_count=Count('books')).order_by('category_name')
    return render(request, 'library/manage_taxonomy.html', {
        'author_form': author_form,
        'category_form': category_form,
        'authors': authors,
        'categories': categories,
    })


@login_required
def user_upload_pdf(request):
    """Allow any logged-in user to upload personal PDFs/e-books for private use only."""
    if request.method == 'POST':
        form = PersonalPDFUploadForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                book = Book.objects.create(
                    title=form.cleaned_data['title'].strip(),
                    pdf_file=form.cleaned_data['pdf_file'],
                    source=Book.Source.MANUAL,
                    uploaded_by=request.user,
                    is_available=True,
                    is_personal=True,
                    description='Personal PDF uploaded for private reading.',
                )
                author_name = (form.cleaned_data.get('author_name') or '').strip()
                if author_name:
                    author = Author.objects.filter(author_name__iexact=author_name[:200]).first()
                    if not author:
                        author = Author.objects.create(author_name=author_name[:200])
                    BookAuthor.objects.create(book=book, author=author, author_order=1)
                for cat in form.cleaned_data.get('categories') or []:
                    BookCategory.objects.create(book=book, category=cat)
            messages.success(request, f'Uploaded "{book.title}" to your private shelf.')
            return redirect('library:user_upload_pdf')
    else:
        form = PersonalPDFUploadForm()

    personal_books = (
        Book.objects.filter(is_personal=True, uploaded_by=request.user)
        .prefetch_related('authors', 'categories')
        .order_by('-created_at')
    )
    return render(request, 'library/user_upload_pdf.html', {
        'form': form,
        'personal_books': personal_books,
    })


@login_required
def delete_personal_book(request, book_id):
    """Allow a user to delete their own personal uploaded PDF."""
    book = get_object_or_404(Book, book_id=book_id, is_personal=True, uploaded_by=request.user)
    if request.method == 'POST':
        title = book.title
        pdf_path = Path(book.pdf_file.path) if book.pdf_file else None
        book.delete()
        if pdf_path and pdf_path.is_file():
            pdf_path.unlink(missing_ok=True)
        messages.success(request, f'Removed "{title}" from your personal uploads.')
    return redirect('library:user_upload_pdf')


@login_required
def read_book_view(request, book_id):
    """In-browser PDF reader with bookmark/page & progress resume."""
    book = get_object_or_404(Book.objects.prefetch_related('authors'), book_id=book_id)
    if book.is_personal and book.uploaded_by_id != request.user.user_id:
        raise Http404('This personal book is private to its owner.')
    if not book.pdf_file:
        messages.info(request, 'This book does not have an attached PDF file.')
        return redirect('library:book_detail', book_id=book.book_id)

    history, _ = ReadingHistory.objects.get_or_create(
        user=request.user,
        book=book,
        defaults={
            'status': ReadingHistory.Status.CURRENTLY_READING,
            'progress_percentage': 5,
            'started_at': timezone.now(),
        },
    )
    if request.method == 'POST':
        try:
            page_num = max(0, int(request.POST.get('current_page', history.current_page) or 0))
        except ValueError:
            page_num = history.current_page
        try:
            pct = max(0, min(100, int(request.POST.get('progress_percentage', history.progress_percentage) or 0)))
        except ValueError:
            pct = history.progress_percentage
        history.current_page = page_num
        history.progress_percentage = pct
        if pct == 100:
            history.status = ReadingHistory.Status.COMPLETED
        elif pct > 0 and history.status == ReadingHistory.Status.NOT_STARTED:
            history.status = ReadingHistory.Status.CURRENTLY_READING
        history.save()
        messages.success(request, f'Bookmark saved: Page {history.current_page} ({history.progress_percentage}%).')
        return redirect('library:read_book', book_id=book.book_id)

    from reading.models import BookHighlight
    highlights = BookHighlight.objects.filter(user=request.user, book=book).order_by('-created_at')
    return render(request, 'library/read_book.html', {
        'book': book,
        'history': history,
        'highlights': highlights,
        'highlight_colors': BookHighlight.Color.choices,
    })
