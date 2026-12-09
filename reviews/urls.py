from django.urls import path

from . import views

app_name = 'reviews'

urlpatterns = [
    path('my/', views.my_reviews_view, name='my_reviews'),
    path('book/<int:book_id>/submit/', views.submit_or_update_rating, name='submit_rating'),
    path('<int:rating_id>/delete/', views.delete_rating, name='delete_rating'),
    path('moderate/', views.moderate_reviews_view, name='moderate'),
]
