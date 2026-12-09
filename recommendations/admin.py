from django.contrib import admin

from .models import RecommendationLog


@admin.register(RecommendationLog)
class RecommendationLogAdmin(admin.ModelAdmin):
    list_display = (
        'user', 'book', 'content_score', 'collaborative_score',
        'recommendation_score', 'generated_at',
    )
    list_filter = ('generated_at',)
    search_fields = ('user__username', 'book__title', 'recommendation_reason')
    readonly_fields = ('generated_at',)
