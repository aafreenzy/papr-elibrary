import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse

from reading.models import ReadingList
from .forms import (
    RegistrationForm,
    StyledAuthenticationForm,
    UserInterestsForm,
    UserProfileForm,
)
from .models import User, UserInterest, UserProfile


def _ensure_user_defaults(user, full_name='', phone_number='', google_id=''):
    """Ensure a UserProfile and default ReadingList exist for the user."""
    profile, created = UserProfile.objects.get_or_create(
        user=user,
        defaults={
            'full_name': full_name.strip(),
            'phone_number': phone_number.strip(),
            'google_id': google_id,
        },
    )
    if not created:
        changed = False
        if full_name and not profile.full_name:
            profile.full_name = full_name.strip()
            changed = True
        if phone_number and not profile.phone_number:
            profile.phone_number = phone_number.strip()
            changed = True
        if google_id and not profile.google_id:
            profile.google_id = google_id
            changed = True
        if changed:
            profile.save()
    ReadingList.objects.get_or_create(user=user, list_name='My Favorites')
    return profile


def register_view(request):
    """Register a new reader account with atomic profile and default reading list creation."""
    if request.user.is_authenticated:
        return redirect('dashboard:user_dashboard')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save(commit=False)
                user.email = form.cleaned_data['email']
                user.role = User.Role.READER
                user.save()
                _ensure_user_defaults(
                    user,
                    full_name=form.cleaned_data.get('full_name', ''),
                    phone_number=form.cleaned_data.get('phone_number', ''),
                )
            login(request, user)
            messages.success(request, f'Welcome to papr, {user.profile.full_name or user.username}! Pick a few genres to personalize your shelf.')
            return redirect('accounts:onboarding')
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {
        'form': form,
        'google_oauth_enabled': bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET),
    })


class LibraryLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['google_oauth_enabled'] = bool(settings.GOOGLE_OAUTH_CLIENT_ID and settings.GOOGLE_OAUTH_CLIENT_SECRET)
        return ctx

    def form_valid(self, form):
        remember = form.cleaned_data.get('remember_me', True)
        response = super().form_valid(form)
        if not remember:
            self.request.session.set_expiry(0)
        else:
            self.request.session.set_expiry(60 * 60 * 24 * 30)  # 30 days
        profile, _ = UserProfile.objects.get_or_create(user=self.request.user)
        if not profile.onboarding_completed and not self.request.user.interests.exists():
            return redirect('accounts:onboarding')
        return response


class LibraryLogoutView(LogoutView):
    next_page = 'core:landing'


@login_required
def onboarding_view(request):
    """Post-signup genre & reading goal onboarding to power personalized recommendations."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    selected_ids = list(
        UserInterest.objects.filter(user=request.user).values_list('category_id', flat=True)
    )

    if request.method == 'POST':
        interests_form = UserInterestsForm(request.POST)
        goal_raw = request.POST.get('annual_reading_goal')
        if interests_form.is_valid():
            with transaction.atomic():
                chosen_categories = interests_form.cleaned_data['categories']
                UserInterest.objects.filter(user=request.user).exclude(
                    category__in=chosen_categories
                ).delete()
                for category in chosen_categories:
                    UserInterest.objects.update_or_create(
                        user=request.user,
                        category=category,
                        defaults={'preference_weight': 4.00},
                    )
                if goal_raw and goal_raw.isdigit():
                    goal = max(1, min(365, int(goal_raw)))
                    profile.annual_reading_goal = goal
                profile.onboarding_completed = True
                profile.save()
            messages.success(request, 'Preferences saved! Here are books tailored to your taste.')
            return redirect('recommendations:for_you')
    else:
        interests_form = UserInterestsForm(initial={'categories': selected_ids})

    return render(request, 'accounts/onboarding.html', {
        'profile': profile,
        'interests_form': interests_form,
    })


def google_login_view(request):
    """Initiate Google OAuth 2.0 sign-in/sign-up flow."""
    client_id = settings.GOOGLE_OAUTH_CLIENT_ID
    client_secret = settings.GOOGLE_OAUTH_CLIENT_SECRET
    if not client_id or not client_secret:
        messages.warning(
            request,
            'Google Sign-In is not configured yet. Add GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET to your .env file.',
        )
        return redirect('accounts:login')

    state = secrets.token_urlsafe(24)
    request.session['google_oauth_state'] = state
    # Build redirect_uri: use explicit setting, or auto-build from request
    # Must exactly match what's registered in Google Console
    redirect_uri = (
        settings.GOOGLE_OAUTH_REDIRECT_URI
        or request.build_absolute_uri(reverse('accounts:google_callback'))
    )
    params = urlencode({
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': state,
        'access_type': 'online',
        'prompt': 'select_account',
    })
    return redirect(f'https://accounts.google.com/o/oauth2/v2/auth?{params}')


def google_callback_view(request):
    """Handle Google OAuth 2.0 callback, create/link user, and redirect to onboarding or dashboard."""
    expected_state = request.session.pop('google_oauth_state', None)
    received_state = request.GET.get('state')
    code = request.GET.get('code')

    if not expected_state or expected_state != received_state or not code:
        messages.error(request, 'Google sign-in could not be verified. Please try again.')
        return redirect('accounts:login')

    redirect_uri = settings.GOOGLE_OAUTH_REDIRECT_URI or request.build_absolute_uri(reverse('accounts:google_callback'))
    try:
        token_resp = requests.post(
            'https://oauth2.googleapis.com/token',
            data={
                'code': code,
                'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
                'client_secret': settings.GOOGLE_OAUTH_CLIENT_SECRET,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
            },
            timeout=10,
        )
        token_resp.raise_for_status()
        access_token = token_resp.json().get('access_token')
        if not access_token:
            raise ValueError('Missing access_token in Google response.')

        userinfo_resp = requests.get(
            'https://www.googleapis.com/oauth2/v3/userinfo',
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=10,
        )
        userinfo_resp.raise_for_status()
        info = userinfo_resp.json()
    except Exception:
        messages.error(request, 'Could not complete Google Sign-In. Please try again or use email login.')
        return redirect('accounts:login')

    email = (info.get('email') or '').strip().lower()
    google_id = str(info.get('sub') or '').strip()
    full_name = (info.get('name') or '').strip()
    if not email:
        messages.error(request, 'Google account did not provide an email address.')
        return redirect('accounts:login')

    with transaction.atomic():
        user = User.objects.filter(email__iexact=email).first()
        is_new_user = False
        if not user:
            base_username = email.split('@')[0][:24] or 'reader'
            username = base_username
            suffix = 1
            while User.objects.filter(username=username).exists():
                username = f'{base_username}_{suffix}'
                suffix += 1
            user = User(username=username, email=email, role=User.Role.READER)
            user.set_unusable_password()
            user.save()
            is_new_user = True
        profile = _ensure_user_defaults(user, full_name=full_name, google_id=google_id)

    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    request.session.set_expiry(60 * 60 * 24 * 30)
    if is_new_user or (not profile.onboarding_completed and not user.interests.exists()):
        messages.success(request, f'Welcome to papr, {profile.full_name or user.username}!')
        return redirect('accounts:onboarding')
    messages.success(request, f'Signed in as {profile.full_name or user.username}.')
    return redirect('dashboard:user_dashboard')


@login_required
def profile_view(request):
    """Manage user profile details and genre/category reading interests."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    selected_ids = list(
        UserInterest.objects.filter(user=request.user).values_list('category_id', flat=True)
    )

    if request.method == 'POST':
        profile_form = UserProfileForm(request.POST, request.FILES, instance=profile)
        interests_form = UserInterestsForm(request.POST)
        if profile_form.is_valid() and interests_form.is_valid():
            with transaction.atomic():
                profile_form.save()
                chosen_categories = interests_form.cleaned_data['categories']
                UserInterest.objects.filter(user=request.user).exclude(
                    category__in=chosen_categories
                ).delete()
                for category in chosen_categories:
                    UserInterest.objects.update_or_create(
                        user=request.user,
                        category=category,
                        defaults={'preference_weight': 4.00},
                    )
            messages.success(request, 'Your profile and reading interests have been updated.')
            return redirect('accounts:profile')
    else:
        profile_form = UserProfileForm(instance=profile)
        interests_form = UserInterestsForm(initial={'categories': selected_ids})

    return render(request, 'accounts/profile.html', {
        'profile': profile,
        'profile_form': profile_form,
        'interests_form': interests_form,
        'selected_count': len(selected_ids),
    })
