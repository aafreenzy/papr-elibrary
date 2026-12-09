from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.LibraryLoginView.as_view(), name='login'),
    path('logout/', views.LibraryLogoutView.as_view(), name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('onboarding/', views.onboarding_view, name='onboarding'),
    path('google/login/', views.google_login_view, name='google_login'),
    path('google/callback/', views.google_callback_view, name='google_callback'),
]
