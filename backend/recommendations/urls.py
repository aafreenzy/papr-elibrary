from django.urls import path

from . import views

app_name = 'recommendations'

urlpatterns = [
    path('', views.for_you_view, name='for_you'),
    path('matcher/', views.book_matcher_view, name='book_matcher'),
    path('evaluation/', views.evaluation_view, name='evaluation'),
]
