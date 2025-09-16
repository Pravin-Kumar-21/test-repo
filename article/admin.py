from django.contrib import admin
from .models import NewsData

@admin.register(NewsData)
class NewsDataAdmin(admin.ModelAdmin):
    list_display = ('id', 'user_prompt')
    search_fields = ('user_prompt',)
    list_filter = ('user_prompt',)
