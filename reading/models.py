from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class ReadingList(models.Model):
    """Personal named reading list owned by a user."""

    list_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reading_lists',
        db_column='user_id',
    )
    list_name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default='')
    is_private = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'reading_lists'
        ordering = ['list_name']
        constraints = [
            models.UniqueConstraint(fields=['user', 'list_name'], name='uq_reading_list_user_name'),
        ]

    def __str__(self) -> str:
        return f'{self.user.username}: {self.list_name}'


class ReadingListItem(models.Model):
    """Book saved inside a personal reading list (no duplicates per list)."""

    item_id = models.BigAutoField(primary_key=True)
    reading_list = models.ForeignKey(
        ReadingList,
        on_delete=models.CASCADE,
        related_name='items',
        db_column='list_id',
    )
    book = models.ForeignKey(
        'library.Book',
        on_delete=models.CASCADE,
        related_name='reading_list_entries',
        db_column='book_id',
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'reading_list_items'
        ordering = ['-added_at']
        constraints = [
            models.UniqueConstraint(fields=['reading_list', 'book'], name='uq_list_item_list_book'),
        ]

    def __str__(self) -> str:
        return f'{self.reading_list.list_name} -> {self.book.title}'


class ReadingHistory(models.Model):
    """Tracks a user's reading status and progress percentage for a book."""

    class Status(models.TextChoices):
        NOT_STARTED = 'not_started', 'Not Started'
        CURRENTLY_READING = 'currently_reading', 'Currently Reading'
        COMPLETED = 'completed', 'Completed'

    history_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reading_history',
        db_column='user_id',
    )
    book = models.ForeignKey(
        'library.Book',
        on_delete=models.CASCADE,
        related_name='reader_histories',
        db_column='book_id',
    )
    status = models.CharField(
        max_length=25,
        choices=Status.choices,
        default=Status.NOT_STARTED,
        db_index=True,
    )
    progress_percentage = models.PositiveSmallIntegerField(
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    current_page = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(blank=True, null=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    last_accessed = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        db_table = 'reading_history'
        ordering = ['-last_accessed']
        constraints = [
            models.UniqueConstraint(fields=['user', 'book'], name='uq_reading_history_user_book'),
            models.CheckConstraint(
                condition=Q(progress_percentage__gte=0) & Q(progress_percentage__lte=100),
                name='chk_reading_progress_0_100',
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'status'], name='idx_history_user_status'),
        ]

    def save(self, *args, **kwargs):
        now = timezone.now()
        if self.progress_percentage == 100 and self.status != self.Status.COMPLETED:
            self.status = self.Status.COMPLETED
        if self.status == self.Status.CURRENTLY_READING and not self.started_at:
            self.started_at = now
            self.completed_at = None
        elif self.status == self.Status.COMPLETED:
            if not self.started_at:
                self.started_at = now
            if not self.completed_at:
                self.completed_at = now
            self.progress_percentage = 100
        elif self.status == self.Status.NOT_STARTED:
            self.completed_at = None
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.user.username} - {self.book.title} ({self.status}, {self.progress_percentage}%)'


class BookHighlight(models.Model):
    """Saved quote, highlight, or code snippet from a book for the user's Quotes & Mood Board."""

    class Color(models.TextChoices):
        AMBER = 'amber', 'Warm Amber'
        SAGE = 'sage', 'Forest Sage'
        ROSE = 'rose', 'Muted Rose'
        SLATE = 'slate', 'Ink Slate'

    highlight_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='book_highlights',
        db_column='user_id',
    )
    book = models.ForeignKey(
        'library.Book',
        on_delete=models.CASCADE,
        related_name='highlights',
        db_column='book_id',
    )
    quote_text = models.TextField()
    note = models.TextField(blank=True, default='')
    page_number = models.PositiveIntegerField(blank=True, null=True)
    color = models.CharField(max_length=16, choices=Color.choices, default=Color.AMBER)
    mood_tag = models.CharField(max_length=40, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'book_highlights'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at'], name='idx_hl_user_created'),
            models.Index(fields=['user', 'mood_tag'], name='idx_hl_user_mood'),
        ]

    def __str__(self) -> str:
        return f'{self.user.username} · {self.book.title}: {self.quote_text[:40]}'
