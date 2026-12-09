from django.contrib import admin

from .models import ReadingHistory, ReadingList, ReadingListItem


class ReadingListItemInline(admin.TabularInline):
    model = ReadingListItem
    extra = 0
    autocomplete_fields = ('book',)


@admin.register(ReadingList)
class ReadingListAdmin(admin.ModelAdmin):
    list_display = ('list_name', 'user', 'created_at', 'updated_at')
    search_fields = ('list_name', 'user__username')
    inlines = (ReadingListItemInline,)


@admin.register(ReadingListItem)
class ReadingListItemAdmin(admin.ModelAdmin):
    list_display = ('reading_list', 'book', 'added_at')
    search_fields = ('reading_list__list_name', 'book__title')


@admin.register(ReadingHistory)
class ReadingHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'book', 'status', 'progress_percentage', 'last_accessed')
    list_filter = ('status', 'last_accessed')
    search_fields = ('user__username', 'book__title')
