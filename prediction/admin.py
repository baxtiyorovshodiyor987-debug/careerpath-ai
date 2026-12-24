from django.contrib import admin

from .models import Profession, RoadmapCache, SkillRecord, SourceResult

admin.site.register(Profession, list_display=["title", "category", "salary_min", "salary_max", "learn_months"], list_filter=["category"])
admin.site.register(SkillRecord, list_display=["student", "accuracy", "top_profession", "top_match", "created_at"])
admin.site.register(SourceResult, list_display=["student", "source", "consent_at"])
admin.site.register(RoadmapCache, list_display=["profession", "checksum", "source", "updated_at"])
