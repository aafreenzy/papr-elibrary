from django.urls import path

from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.user_dashboard, name='user_dashboard'),
    path('admin-analytics/', views.admin_dashboard, name='admin_dashboard'),
    path('users/', views.manage_users_view, name='manage_users'),
    path('users/<int:user_id>/toggle-active/', views.toggle_user_active, name='toggle_user_active'),
]
