from django.db import models

class NewsData(models.Model):
    news_article_urls = models.JSONField(default=list, blank=True)
    user_prompt = models.CharField(max_length=500, blank=True)
