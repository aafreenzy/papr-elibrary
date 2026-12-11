"""
External Book Metadata API integration (Open Library primary, Google Books optional)
and transactional MySQL/SQLite book import with duplicate prevention and caching.
"""

import hashlib
import logging
import time
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .models import APIImportLog, Author, Book, BookAuthor, BookCategory, Category

logger = logging.getLogger(__name__)


class ExternalAPIError(Exception):
    """Raised when an external book metadata provider fails or times out."""


class OpenLibraryClient:
    """HTTP client for Open Library Search and Books APIs with retry, timeout, and caching."""

    def __init__(self, base_url: str | None = None, timeout: int | None = None):
        self.base_url = (base_url or settings.OPEN_LIBRARY_BASE_URL).rstrip('/')
        self.timeout = timeout or settings.OPEN_LIBRARY_TIMEOUT_SECONDS
        self.session = requests.Session()
        retry = Retry(
            total=2,
            backoff_factor=0.4,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=['GET'],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount('https://', adapter)
        self.session.mount('http://', adapter)

    def search_books(
        self,
        query: str,
        search_type: str = 'title',
        page: int = 1,
        limit: int = 12,
    ) -> dict[str, Any]:
        """
        Searches Open Library by title, author, or ISBN with short-lived caching.
        Returns {'results': [...], 'num_found': int, 'cached': bool}.
        """
        cleaned = (query or '').strip()
        if not cleaned:
            return {'results': [], 'num_found': 0, 'cached': False}

        raw_key = f'ol_search:{search_type}:{cleaned.lower()}:{page}:{limit}'
        cache_key = f'ol_search_{hashlib.sha256(raw_key.encode()).hexdigest()[:24]}'
        cached_payload = cache.get(cache_key)
        if cached_payload is not None:
            return {**cached_payload, 'cached': True}

        params: dict[str, Any] = {'page': page, 'limit': limit}
        if search_type == 'author':
            params['author'] = cleaned
        elif search_type == 'isbn':
            params['isbn'] = cleaned
        else:
            params['title'] = cleaned

        try:
            resp = self.session.get(
                f'{self.base_url}/search.json',
                params=params,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.Timeout as exc:
            logger.warning('Open Library timeout for query=%s: %s', cleaned, exc)
            raise ExternalAPIError('Open Library request timed out. Please try again later.') from exc
        except requests.RequestException as exc:
            logger.warning('Open Library request error for query=%s: %s', cleaned, exc)
            raise ExternalAPIError('Open Library API is currently unavailable.') from exc
        except ValueError as exc:
            raise ExternalAPIError('Received invalid JSON from Open Library API.') from exc

        normalized_results = []
        for doc in data.get('docs', []):
            isbn_list = doc.get('isbn') or []
            isbn = next((str(i).strip() for i in isbn_list if len(str(i).strip()) in (10, 13)), '')
            if not isbn and isbn_list:
                isbn = str(isbn_list[0]).strip()[:20]

            cover_id = doc.get('cover_i')
            cover_url = ''
            if cover_id:
                cover_url = f'https://covers.openlibrary.org/b/id/{cover_id}-L.jpg'
            elif isbn:
                cover_url = f'https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg'

            work_key = doc.get('key', '')
            external_url = f'https://openlibrary.org{work_key}' if work_key else ''
            subjects = [s for s in (doc.get('subject') or [])[:3] if isinstance(s, str)]
            authors = [a for a in (doc.get('author_name') or [])[:4] if isinstance(a, str)]
            langs = doc.get('language') or []
            language = 'English' if ('eng' in langs or not langs) else str(langs[0]).upper()

            normalized_results.append({
                'external_id': work_key or isbn or doc.get('title', '')[:60],
                'title': (doc.get('title') or 'Untitled')[:300],
                'authors': authors,
                'isbn': isbn,
                'publisher': ((doc.get('publisher') or [''])[0])[:200],
                'publication_year': doc.get('first_publish_year'),
                'language': language[:60],
                'categories': subjects,
                'description': '',
                'cover_image_url': cover_url,
                'external_reading_url': external_url,
                'provider': Book.Source.OPEN_LIBRARY,
            })

        payload = {
            'results': normalized_results,
            'num_found': int(data.get('numFound') or len(normalized_results)),
            'cached': False,
        }
        cache.set(cache_key, payload, timeout=300)
        return payload

    def fetch_work_description(self, work_key: str) -> str:
        """Optionally enriches description from /works/<id>.json; returns '' on failure."""
        if not work_key or not work_key.startswith('/works/'):
            return ''
        cache_key = f'ol_work_desc_{hashlib.sha256(work_key.encode()).hexdigest()[:24]}'
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
        try:
            resp = self.session.get(f'{self.base_url}{work_key}.json', timeout=self.timeout)
            if resp.status_code != 200:
                return ''
            data = resp.json()
            desc = data.get('description', '')
            if isinstance(desc, dict):
                desc = desc.get('value', '')
            desc = str(desc or '').strip()
            cache.set(cache_key, desc, timeout=600)
            return desc
        except requests.RequestException:
            return ''


class BookImportService:
    """Handles duplicate detection and atomic persistence of imported books."""

    @staticmethod
    def find_existing_book(isbn: str, title: str, authors: list[str]) -> Book | None:
        cleaned_isbn = (isbn or '').strip()
        if cleaned_isbn:
            existing = Book.objects.filter(isbn=cleaned_isbn).first()
            if existing:
                return existing

        cleaned_title = (title or '').strip()
        if cleaned_title:
            candidates = Book.objects.filter(title__iexact=cleaned_title)
            if authors:
                first_author = authors[0].strip()
                match = candidates.filter(authors__author_name__iexact=first_author).first()
                if match:
                    return match
            elif candidates.exists():
                return candidates.first()
        return None

    @classmethod
    def import_book(cls, metadata: dict[str, Any], imported_by=None) -> tuple[Book | None, str]:
        """
        Persists book metadata into relational tables atomically and records APIImportLog.
        Returns (book, status) where status is 'success', 'duplicate', or 'failed'.
        """
        provider = metadata.get('provider') or Book.Source.OPEN_LIBRARY
        external_id = str(metadata.get('external_id') or metadata.get('isbn') or metadata.get('title', 'unknown'))[:150]
        title = (metadata.get('title') or '').strip()[:300]
        isbn = (metadata.get('isbn') or '').strip()[:20]
        authors = [a.strip() for a in (metadata.get('authors') or []) if a and a.strip()]
        categories = [c.strip() for c in (metadata.get('categories') or []) if c and c.strip()]

        if not title:
            APIImportLog.objects.create(
                provider=provider,
                external_identifier=external_id,
                imported_by=imported_by,
                status=APIImportLog.Status.FAILED,
                error_message='Cannot import a book without a title.',
            )
            return None, APIImportLog.Status.FAILED

        existing = cls.find_existing_book(isbn=isbn, title=title, authors=authors)
        if existing:
            APIImportLog.objects.create(
                provider=provider,
                external_identifier=external_id,
                book=existing,
                imported_by=imported_by,
                status=APIImportLog.Status.DUPLICATE,
                error_message=f'Duplicate of existing book "{existing.title}" (ID {existing.book_id}).',
            )
            return existing, APIImportLog.Status.DUPLICATE

        pub_year = metadata.get('publication_year')
        try:
            pub_year = int(pub_year) if pub_year else None
            if pub_year is not None and not (1000 <= pub_year <= 2100):
                pub_year = None
        except (TypeError, ValueError):
            pub_year = None

        with transaction.atomic():
            book = Book.objects.create(
                title=title,
                description=(metadata.get('description') or '').strip(),
                isbn=isbn or None,
                publisher=(metadata.get('publisher') or '').strip()[:200],
                publication_year=pub_year,
                language=(metadata.get('language') or 'English').strip()[:60] or 'English',
                cover_image_url=(metadata.get('cover_image_url') or '').strip()[:500],
                external_reading_url=(metadata.get('external_reading_url') or '').strip()[:500],
                source=provider,
                is_available=True,
            )

            for idx, author_name in enumerate(authors, start=1):
                author = Author.objects.filter(author_name__iexact=author_name[:200]).first()
                if not author:
                    author = Author.objects.create(author_name=author_name[:200])
                BookAuthor.objects.get_or_create(
                    book=book,
                    author=author,
                    defaults={'author_order': idx},
                )

            if not categories:
                categories = ['General']
            for cat_name in categories[:4]:
                clean_cat = cat_name[:120]
                category = Category.objects.filter(category_name__iexact=clean_cat).first()
                if not category:
                    category = Category.objects.create(category_name=clean_cat)
                BookCategory.objects.get_or_create(book=book, category=category)

            APIImportLog.objects.create(
                provider=provider,
                external_identifier=external_id,
                book=book,
                imported_by=imported_by,
                status=APIImportLog.Status.SUCCESS,
            )

        return book, APIImportLog.Status.SUCCESS
