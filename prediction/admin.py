from django.contrib import admin

from .models import Profession, RoadmapCache, SkillRecord

admin.site.register(Profession, list_display=["title", "category", "ideal_vector"], list_filter=["category"])
admin.site.register(SkillRecord, list_display=["student", "semester", "vector", "top_profession", "top_match"])
admin.site.register(RoadmapCache, list_display=["profession", "checksum", "source", "updated_at"])
