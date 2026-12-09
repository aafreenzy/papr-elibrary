from django import forms
from django.core.exceptions import ValidationError

from core.validators import validate_pdf_upload
from .models import Author, Book, Category


class BookForm(forms.ModelForm):
    """Administrator form for creating and editing books with authors, categories, and PDF upload."""

    authors = forms.ModelMultipleChoiceField(
        queryset=Author.objects.order_by('author_name'),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'}),
    )
    new_authors = forms.CharField(
        required=False,
        help_text='Optional: comma-separated author names to create and link.',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Donald Knuth, Edsger Dijkstra'}),
    )
    categories = forms.ModelMultipleChoiceField(
        queryset=Category.objects.order_by('category_name'),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '5'}),
    )

    class Meta:
        model = Book
        fields = (
            'title', 'isbn', 'publisher', 'publication_year', 'language',
            'page_count', 'description', 'cover_image_url', 'cover_image',
            'external_reading_url', 'pdf_file', 'is_available',
        )
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'isbn': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '10 or 13 digit ISBN (optional)'}),
            'publisher': forms.TextInput(attrs={'class': 'form-control'}),
            'publication_year': forms.NumberInput(attrs={'class': 'form-control', 'min': 1000, 'max': 2100}),
            'language': forms.TextInput(attrs={'class': 'form-control'}),
            'page_count': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'cover_image_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://...'}),
            'cover_image': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'external_reading_url': forms.URLInput(attrs={'class': 'form-control', 'placeholder': 'https://openlibrary.org/...'}),
            'pdf_file': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': '.pdf,application/pdf'}),
            'is_available': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean_isbn(self):
        isbn = (self.cleaned_data.get('isbn') or '').strip()
        if not isbn:
            return None
        qs = Book.objects.filter(isbn=isbn)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError('A book with this ISBN already exists in the catalogue.')
        return isbn


class PDFUploadForm(forms.Form):
    """Dedicated administrator PDF upload form for an existing book."""

    book = forms.ModelChoiceField(
        queryset=Book.objects.order_by('title'),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    pdf_file = forms.FileField(
        validators=[validate_pdf_upload],
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,application/pdf'}),
        help_text='PDF files only (max 15 MB).',
    )


class PersonalPDFUploadForm(forms.Form):
    """Form for readers to upload personal PDFs/e-books for private use only."""

    title = forms.CharField(
        max_length=300,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Book or document title'}),
    )
    author_name = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Author (optional)'}),
    )
    categories = forms.ModelMultipleChoiceField(
        queryset=Category.objects.order_by('category_name'),
        required=False,
        widget=forms.SelectMultiple(attrs={'class': 'form-select', 'size': '4'}),
    )
    pdf_file = forms.FileField(
        validators=[validate_pdf_upload],
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': '.pdf,application/pdf'}),
        help_text='Private to your account only. PDF files up to 15 MB.',
    )


class AuthorForm(forms.ModelForm):
    class Meta:
        model = Author
        fields = ('author_name', 'birth_year', 'biography')
        widgets = {
            'author_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Author full name'}),
            'birth_year': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'Optional (e.g. 1952)'}),
            'biography': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ('category_name', 'description')
        widgets = {
            'category_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Category / Genre name'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
        }


class OpenLibrarySearchForm(forms.Form):
    SEARCH_TYPES = [
        ('title', 'Title'),
        ('author', 'Author'),
        ('isbn', 'ISBN'),
    ]
    query = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Search Open Library by title, author, or ISBN...'}),
    )
    search_type = forms.ChoiceField(
        choices=SEARCH_TYPES,
        initial='title',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
