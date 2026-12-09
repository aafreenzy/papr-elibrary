from django import forms
from django.core.exceptions import ValidationError

from .models import ReadingHistory, ReadingList


class ReadingListForm(forms.ModelForm):
    class Meta:
        model = ReadingList
        fields = ('list_name',)
        widgets = {
            'list_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Exam Prep, Weekend Reads'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_list_name(self):
        name = self.cleaned_data['list_name'].strip()
        if not name:
            raise ValidationError('List name cannot be empty.')
        if self.user is not None:
            qs = ReadingList.objects.filter(user=self.user, list_name__iexact=name)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError('You already have a reading list with that name.')
        return name


class ReadingProgressForm(forms.ModelForm):
    class Meta:
        model = ReadingHistory
        fields = ('status', 'progress_percentage')
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'progress_percentage': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'min': 0, 'max': 100}),
        }

    def clean_progress_percentage(self):
        val = self.cleaned_data.get('progress_percentage')
        if val is None or val < 0 or val > 100:
            raise ValidationError('Progress percentage must be between 0 and 100.')
        return val
