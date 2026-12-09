from django.contrib import admin

from .models import Rating


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ('book', 'user', 'rating', 'is_approved', 'created_at')
    list_filter = ('rating', 'is_approved', 'created_at')
    search_fields = ('book__title', 'user__username', 'review_text')
    actions = ('approve_reviews', 'hide_reviews')

    @admin.action(description='Approve selected reviews')
    def approve_reviews(self, request, queryset):
        queryset.update(is_approved=True)

    @admin.action(description='Hide selected reviews')
    def hide_reviews(self, request, queryset):
        queryset.update(is_approved=False)
