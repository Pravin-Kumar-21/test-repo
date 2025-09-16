from django import urls
from django.urls import path
from . import views 

urlpatterns = [
    path('news-urls/', views.NewsDataView.as_view(), name='news-urls'),
]