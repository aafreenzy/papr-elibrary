from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from library.models import Category
from .models import UserProfile

User = get_user_model()


class RegistrationForm(UserCreationForm):
    """User registration form enforcing unique email, full name, and optional phone number."""

    full_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Your full name',
            'autocomplete': 'name',
        }),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'you@example.com',
            'autocomplete': 'email',
        }),
    )
    phone_number = forms.CharField(
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Contact number (optional)',
            'autocomplete': 'tel',
        }),
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'full_name', 'phone_number')
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Choose a username',
                'autocomplete': 'username',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'At least 8 characters',
            'autocomplete': 'new-password',
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Confirm password',
            'autocomplete': 'new-password',
        })

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email


class StyledAuthenticationForm(AuthenticationForm):
    """Login form supporting username or email with Remember Me and browser autofill."""

    username = forms.CharField(
        label='Username or Email',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Username or email address',
            'autocomplete': 'username',
            'autofocus': True,
        }),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password',
            'autocomplete': 'current-password',
        }),
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        label='Keep me signed in on this device',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )

    def clean_username(self):
        value = (self.cleaned_data.get('username') or '').strip()
        if '@' in value:
            matched = User.objects.filter(email__iexact=value).first()
            if matched:
                return matched.username
        return value


class UserProfileForm(forms.ModelForm):
    """Profile editing form for full name, phone, preferred language, reading goal, bio, and avatar."""

    LANGUAGE_CHOICES = [
        ('English', 'English'),
        ('Hindi', 'Hindi'),
        ('Spanish', 'Spanish'),
        ('French', 'French'),
        ('German', 'German'),
        ('Other', 'Other'),
    ]

    preferred_language = forms.ChoiceField(
        choices=LANGUAGE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    annual_reading_goal = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=365,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 365}),
    )

    class Meta:
        model = UserProfile
        fields = ('full_name', 'phone_number', 'preferred_language', 'annual_reading_goal', 'bio', 'profile_image')
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Your full name'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Contact number (optional)'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Tell us about your reading interests...'}),
            'profile_image': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }

    def clean_annual_reading_goal(self):
        val = self.cleaned_data.get('annual_reading_goal')
        if val is None:
            return getattr(self.instance, 'annual_reading_goal', 12) or 12
        return val

    def clean_profile_image(self):
        img = self.cleaned_data.get('profile_image')
        if img and hasattr(img, 'size') and img.size > 2 * 1024 * 1024:
            raise forms.ValidationError('Profile image must be 2 MB or smaller.')
        return img


class UserInterestsForm(forms.Form):
    """Allows users to select favorite categories to guide recommendations."""

    categories = forms.ModelMultipleChoiceField(
        queryset=Category.objects.order_by('category_name'),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        label='Favorite Genres & Categories',
    )
