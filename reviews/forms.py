from django import forms
from django.core.exceptions import ValidationError

from .models import Rating


class RatingForm(forms.ModelForm):
    RATING_CHOICES = [
        (5, '5 - Excellent'),
        (4, '4 - Very Good'),
        (3, '3 - Good'),
        (2, '2 - Fair'),
        (1, '1 - Poor'),
    ]

    rating = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Rating
        fields = ('rating', 'review_text')
        widgets = {
            'review_text': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Share your thoughts about this book (optional)...',
            }),
        }

    def clean_rating(self):
        val = self.cleaned_data.get('rating')
        if val not in (1, 2, 3, 4, 5):
            raise ValidationError('Rating must be between 1 and 5.')
        return val
