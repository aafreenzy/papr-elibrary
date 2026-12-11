from django.conf import settings
from django.db import models


class RecommendationLog(models.Model):
    """Persists explainable hybrid recommendation scores generated for users."""

    recommendation_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recommendation_logs',
        db_column='user_id',
    )
    book = models.ForeignKey(
        'library.Book',
        on_delete=models.CASCADE,
        related_name='recommendation_logs',
        db_column='book_id',
    )
    content_score = models.DecimalField(max_digits=5, decimal_places=4, default=0.0000)
    collaborative_score = models.DecimalField(max_digits=5, decimal_places=4, default=0.0000)
    recommendation_score = models.DecimalField(max_digits=5, decimal_places=4, db_index=True)
    recommendation_reason = models.TextField()
    generated_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'recommendation_logs'
        ordering = ['-generated_at', '-recommendation_score']
        indexes = [
            models.Index(fields=['user', 'generated_at'], name='idx_reclog_user_time'),
        ]

    def __str__(self) -> str:
        return f'{self.user.username} -> {self.book.title} ({self.recommendation_score})'


class RecommendationFeedback(models.Model):
    """Stores user recommendation feedback (Not Interested / Show More Like This)."""

    class FeedbackType(models.TextChoices):
        NOT_INTERESTED = 'not_interested', 'Not Interested'
        MORE_LIKE_THIS = 'more_like_this', 'Show More Like This'

    feedback_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='recommendation_feedback',
        db_column='user_id',
    )
    book = models.ForeignKey(
        'library.Book',
        on_delete=models.CASCADE,
        related_name='recommendation_feedback',
        db_column='book_id',
    )
    feedback_type = models.CharField(max_length=24, choices=FeedbackType.choices, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'recommendation_feedback'
        constraints = [
            models.UniqueConstraint(fields=['user', 'book'], name='uq_rec_feedback_user_book'),
        ]

    def __str__(self) -> str:
        return f'{self.user.username}: {self.feedback_type} -> {self.book.title}'
