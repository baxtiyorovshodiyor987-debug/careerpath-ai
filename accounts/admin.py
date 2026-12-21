from django.contrib import admin

from .models import StudentProfile

admin.site.register(StudentProfile, list_display=["full_name", "university", "current_course", "telegram_id"])
