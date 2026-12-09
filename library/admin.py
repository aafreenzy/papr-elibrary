from django.contrib import admin

from .models import APIImportLog, Author, Book, BookAuthor, BookCategory, Category


class BookAuthorInline(admin.TabularInline):
    model = BookAuthor
    extra = 1
    autocomplete_fields = ('author',)


class BookCategoryInline(admin.TabularInline):
    model = BookCategory
    extra = 1
    autocomplete_fields = ('category',)


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ('author_name', 'birth_year')
    search_fields = ('author_name',)
    ordering = ('author_name',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('category_name', 'slug')
    search_fields = ('category_name', 'slug')
    prepopulated_fields = {'slug': ('category_name',)}


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = (
        'title', 'isbn', 'language', 'publication_year',
        'source', 'is_available', 'created_at',
    )
    list_filter = ('language', 'source', 'is_available', 'publication_year', 'categories')
    search_fields = ('title', 'isbn', 'publisher', 'authors__author_name')
    inlines = (BookAuthorInline, BookCategoryInline)
    date_hierarchy = 'created_at'


@admin.register(APIImportLog)
class APIImportLogAdmin(admin.ModelAdmin):
    list_display = ('provider', 'external_identifier', 'status', 'book', 'imported_by', 'imported_at')
    list_filter = ('provider', 'status', 'imported_at')
    search_fields = ('external_identifier', 'book__title', 'error_message')
    readonly_fields = ('imported_at',)
