from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class User(AbstractUser):
    """Custom user model extending Django's AbstractUser with role-based access control."""

    class Role(models.TextChoices):
        READER = 'reader', 'Reader'
        ADMIN = 'admin', 'Administrator'

    id = None
    user_id = models.BigAutoField(primary_key=True)
    email = models.EmailField(unique=True, max_length=254)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.READER,
        db_index=True,
    )

    class Meta:
        db_table = 'users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    @property
    def is_library_admin(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser or self.is_staff

    def __str__(self) -> str:
        return f'{self.username} ({self.role})'


# Auto-create UserProfile for every new User (including superusers created via createsuperuser)
from django.db.models.signals import post_save  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver(post_save, sender=User)
def _auto_create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.get_or_create(user=instance)


class UserProfile(models.Model):
    """Extended profile details linked 1:1 to a user."""

    profile_id = models.BigAutoField(primary_key=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
        db_column='user_id',
    )
    full_name = models.CharField(max_length=150, blank=True, default='')
    phone_number = models.CharField(max_length=20, blank=True, default='')
    google_id = models.CharField(max_length=100, blank=True, default='', db_index=True)
    onboarding_completed = models.BooleanField(default=False)
    profile_image = models.ImageField(upload_to='profiles/', blank=True, null=True)
    preferred_language = models.CharField(max_length=50, default='English')
    bio = models.TextField(blank=True, default='')
    annual_reading_goal = models.PositiveSmallIntegerField(
        default=12,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'user_profiles'
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self) -> str:
        return self.full_name or self.user.username


class UserInterest(models.Model):
    """User's preferred book categories with preference weights for cold-start recommendations."""

    interest_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='interests',
        db_column='user_id',
    )
    category = models.ForeignKey(
        'library.Category',
        on_delete=models.CASCADE,
        related_name='interested_users',
        db_column='category_id',
    )
    preference_weight = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=1.00,
        validators=[MinValueValidator(0.10), MaxValueValidator(5.00)],
    )

    class Meta:
        db_table = 'user_interests'
        verbose_name = 'User Interest'
        verbose_name_plural = 'User Interests'
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'category'],
                name='uq_user_interest_user_category',
            ),
            models.CheckConstraint(
                condition=Q(preference_weight__gt=0) & Q(preference_weight__lte=5),
                name='chk_user_interest_weight_range',
            ),
        ]
        indexes = [
            models.Index(fields=['user', 'category'], name='idx_user_interest_user_cat'),
        ]

    def __str__(self) -> str:
        return f'{self.user.username} -> {self.category.category_name} ({self.preference_weight})'
