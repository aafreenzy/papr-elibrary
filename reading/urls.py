from django.urls import path

from . import views

app_name = 'reading'

urlpatterns = [
    path('lists/', views.reading_lists_view, name='lists'),
    path('lists/<int:list_id>/rename/', views.rename_reading_list, name='rename_list'),
    path('lists/<int:list_id>/delete/', views.delete_reading_list, name='delete_list'),
    path('lists/add/<int:book_id>/', views.add_to_reading_list, name='add_to_list'),
    path('lists/<int:list_id>/remove/<int:book_id>/', views.remove_from_reading_list, name='remove_from_list'),
    path('history/', views.reading_history_view, name='history'),
    path('history/update/<int:book_id>/', views.update_reading_progress, name='update_progress'),
    path('history/quick-log/', views.quick_log_read, name='quick_log_read'),
    path('highlights/', views.highlights_moodboard_view, name='highlights'),
    path('highlights/add/<int:book_id>/', views.add_highlight_view, name='add_highlight'),
    path('highlights/delete/<int:highlight_id>/', views.delete_highlight_view, name='delete_highlight'),
]
