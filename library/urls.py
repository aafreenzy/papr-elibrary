from django.urls import path

from . import views

app_name = 'library'

urlpatterns = [
    path('', views.explore_books, name='explore'),
    path('<int:book_id>/', views.book_detail, name='book_detail'),
    path('<int:book_id>/read/', views.read_book_view, name='read_book'),
    path('<int:book_id>/pdf/', views.download_book_pdf, name='download_pdf'),
    path('<int:book_id>/delete-personal/', views.delete_personal_book, name='delete_personal_book'),
    path('my-uploads/', views.user_upload_pdf, name='user_upload_pdf'),
    path('import/', views.api_import_view, name='api_import'),
    path('manage/', views.manage_books, name='manage_books'),
    path('add/', views.book_create, name='book_create'),
    path('<int:book_id>/edit/', views.book_edit, name='book_edit'),
    path('<int:book_id>/delete/', views.book_delete, name='book_delete'),
    path('upload-pdf/', views.upload_pdf_view, name='upload_pdf'),
    path('taxonomy/', views.manage_taxonomy, name='manage_taxonomy'),
]
