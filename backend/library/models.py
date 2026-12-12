from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.text import slugify

from core.validators import safe_pdf_upload_path, validate_pdf_upload


class Author(models.Model):
    """Book author entity."""

    author_id = models.BigAutoField(primary_key=True)
    author_name = models.CharField(max_length=200, db_index=True)
    biography = models.TextField(blank=True, default='')
    birth_year = models.IntegerField(
        blank=True,
        null=True,
        validators=[MinValueValidator(-3000), MaxValueValidator(2100)],
    )

    class Meta:
        db_table = 'authors'
        ordering = ['author_name']
        indexes = [
            # BCNF: author_name is a superkey candidate — index for name-based lookups
            models.Index(fields=['author_name'], name='idx_author_name'),
            models.Index(fields=['birth_year'], name='idx_author_birth_year'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(birth_year__isnull=True) | (Q(birth_year__gte=-3000) & Q(birth_year__lte=2100)),
                name='chk_author_birth_year_range',
            ),
        ]

    def __str__(self) -> str:
        return self.author_name


class Category(models.Model):
    """Genre / subject category entity."""

    category_id = models.BigAutoField(primary_key=True)
    category_name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'categories'
        verbose_name_plural = 'Categories'
        ordering = ['category_name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.category_name)[:140]
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.category_name


class Book(models.Model):
    """Core digital library book entity."""

    class Source(models.TextChoices):
        MANUAL = 'manual', 'Manual Entry'
        OPEN_LIBRARY = 'open_library', 'Open Library API'
        GOOGLE_BOOKS = 'google_books', 'Google Books API'

    book_id = models.BigAutoField(primary_key=True)
    title = models.CharField(max_length=300, db_index=True)
    description = models.TextField(blank=True, default='')
    isbn = models.CharField(max_length=20, unique=True, blank=True, null=True)
    publisher = models.CharField(max_length=200, blank=True, default='')
    publication_year = models.IntegerField(
        blank=True,
        null=True,
        db_index=True,
        validators=[MinValueValidator(1000), MaxValueValidator(2100)],
    )
    language = models.CharField(max_length=60, default='English', db_index=True)
    page_count = models.PositiveIntegerField(blank=True, null=True)
    cover_image_url = models.URLField(max_length=500, blank=True, default='')
    cover_image = models.ImageField(upload_to='covers/', blank=True, null=True)
    external_reading_url = models.URLField(max_length=500, blank=True, default='')
    pdf_file = models.FileField(
        upload_to=safe_pdf_upload_path,
        validators=[validate_pdf_upload],
        blank=True,
        null=True,
    )
    source = models.CharField(
        max_length=30,
        choices=Source.choices,
        default=Source.MANUAL,
        db_index=True,
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='uploaded_books',
        db_column='uploaded_by',
    )
    is_available = models.BooleanField(default=True, db_index=True)
    is_personal = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    authors = models.ManyToManyField(Author, through='BookAuthor', related_name='books')
    categories = models.ManyToManyField(Category, through='BookCategory', related_name='books')

    class Meta:
        db_table = 'books'
        ordering = ['-created_at', 'title']
        indexes = [
            models.Index(fields=['title', 'language'], name='idx_book_title_lang'),
            models.Index(fields=['publication_year', 'is_available'], name='idx_book_year_avail'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(publication_year__isnull=True) | (Q(publication_year__gte=1000) & Q(publication_year__lte=2100)),
                name='chk_book_pub_year_range',
            ),
        ]

    def save(self, *args, **kwargs):
        # Store NULL instead of empty string so multiple books without ISBN remain valid under UNIQUE
        if self.isbn is not None:
            cleaned_isbn = self.isbn.strip()
            self.isbn = cleaned_isbn if cleaned_isbn else None
        super().save(*args, **kwargs)

    @property
    def display_cover(self) -> str:
        if self.cover_image:
            return self.cover_image.url
        return self.cover_image_url

    @property
    def has_readable_resource(self) -> bool:
        return bool(self.pdf_file or self.external_reading_url)

    def __str__(self) -> str:
        return self.title


class BookAuthor(models.Model):
    """Junction table resolving M:N relationship between Books and Authors."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, db_column='book_id')
    author = models.ForeignKey(Author, on_delete=models.CASCADE, db_column='author_id')
    author_order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        db_table = 'book_authors'
        ordering = ['author_order']
        constraints = [
            models.UniqueConstraint(fields=['book', 'author'], name='uq_book_author_pair'),
        ]

    def __str__(self) -> str:
        return f'{self.book.title} - {self.author.author_name}'


class BookCategory(models.Model):
    """Junction table resolving M:N relationship between Books and Categories."""

    book = models.ForeignKey(Book, on_delete=models.CASCADE, db_column='book_id')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, db_column='category_id')

    class Meta:
        db_table = 'book_categories'
        constraints = [
            models.UniqueConstraint(fields=['book', 'category'], name='uq_book_category_pair'),
        ]

    def __str__(self) -> str:
        return f'{self.book.title} [{self.category.category_name}]'


class APIImportLog(models.Model):
    """Audit log of external API metadata searches and imports."""

    class Status(models.TextChoices):
        SUCCESS = 'success', 'Success'
        DUPLICATE = 'duplicate', 'Duplicate Skipped'
        FAILED = 'failed', 'Failed'

    import_id = models.BigAutoField(primary_key=True)
    provider = models.CharField(max_length=40, db_index=True)
    external_identifier = models.CharField(max_length=150, db_index=True)
    book = models.ForeignKey(
        Book,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='import_logs',
        db_column='book_id',
    )
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='api_imports',
        db_column='imported_by',
    )
    status = models.CharField(max_length=20, choices=Status.choices, db_index=True)
    imported_at = models.DateTimeField(auto_now_add=True, db_index=True)
    error_message = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'api_import_logs'
        ordering = ['-imported_at']

    def __str__(self) -> str:
        return f'{self.provider}:{self.external_identifier} ({self.status})'
