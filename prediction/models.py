from django.db import models

from accounts.models import StudentProfile

DIMENSIONS = ["Matematika", "Dasturlash", "Mantiq", "Dizayn", "Biznes"]


class Profession(models.Model):
    title = models.CharField(max_length=120, unique=True)
    category = models.CharField(max_length=60)
    description = models.TextField(blank=True)
    ideal_vector = models.JSONField(help_text="[Mat, Das, Mant, Diz, Biz], 0..10")
    salary_range = models.CharField(max_length=60, blank=True, help_text="So'm/oy, taxminiy")
    course_url = models.URLField(blank=True, help_text="Hamkor kurs (referral) havolasi")

    def __str__(self):
        return self.title


class SkillRecord(models.Model):
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="records")
    semester = models.PositiveSmallIntegerField(default=1)
    vector = models.JSONField()
    top_profession = models.ForeignKey(Profession, null=True, blank=True, on_delete=models.SET_NULL)
    top_match = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["semester", "created_at"]


class RoadmapCache(models.Model):
    """LLM output keyed by (profession, rounded vector checksum): shared across students with the same profile."""
    profession = models.ForeignKey(Profession, on_delete=models.CASCADE)
    checksum = models.CharField(max_length=64)
    student = models.ForeignKey(StudentProfile, null=True, blank=True, on_delete=models.SET_NULL)
    roadmap_text = models.TextField()
    source = models.CharField(max_length=20, default="template")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["profession", "checksum"]
