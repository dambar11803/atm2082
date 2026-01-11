from django.urls import path
from . import views

urlpatterns = [
    # Dashboard
    path('', views.dashboard, name='dashboard'),
    
    # Card Management
    path('cards/', views.card_list, name='card_list'),
    path('cards/add/', views.add_new_card, name='add_new_card'),
    path('cards/<int:pk>/', views.card_detail, name='card_detail'),
    path('cards/<int:pk>/edit/', views.edit_card, name='edit_card'),
    path('cards/<int:pk>/delete/', views.delete_card, name='delete_card'),
    
    # Card Actions (NEW - Add these)
    path('cards/<int:pk>/acknowledge/', views.acknowledge_card, name='acknowledge_card'),
    path('cards/<int:pk>/deliver/', views.deliver_card, name='deliver_card'),
    
    # Import/Export
    path('cards/import/', views.import_cards, name='import_cards'),
    path('cards/download-template/', views.download_template, name='download_template'),
]