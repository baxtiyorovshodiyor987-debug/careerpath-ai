from django.conf import settings
from django.db import models


class StudentProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    telegram_id = models.BigIntegerField(null=True, blank=True, unique=True)
    full_name = models.CharField(max_length=150, blank=True)
    university = models.CharField(max_length=200, blank=True)
    current_course = models.PositiveSmallIntegerField(default=1)
    visible_to_companies = models.BooleanField(default=False, help_text="Kompaniyalarga ko'rinishga rozilik")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.full_name or self.user.username
