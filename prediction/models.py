from django.db import models

from accounts.models import StudentProfile

from .ai_engine import DIMENSIONS  # noqa: F401  (re-exported)


class Profession(models.Model):
    title = models.CharField(max_length=120, unique=True)
    title_ru = models.CharField(max_length=120, blank=True)
    title_en = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=60)
    description = models.TextField(blank=True)
    ideal_vector = models.JSONField(help_text="8 o'lchov, 0..10: Mantiq, Matematika, Texnika, Ijodkorlik, Muloqot, Tadbirkorlik, Jismoniy, Diqqat")
    onet_code = models.CharField(max_length=10, blank=True, help_text="Eng yaqin O*NET-SOC kasb kodi")
    holland = models.CharField(max_length=3, blank=True, help_text="O*NET qiziqish kodi, masalan ICR")
    job_zone = models.PositiveSmallIntegerField(null=True, blank=True, help_text="O*NET tayyorgarlik darajasi, 1..5")
    required_skills = models.JSONField(default=list, blank=True, help_text="skills.json dagi id lar, muhimi oldinda")
    salary_min = models.PositiveIntegerField(null=True, blank=True, help_text="mln so'm/oy, bo'sh = ma'lumot yo'q")
    salary_max = models.PositiveIntegerField(null=True, blank=True, help_text="mln so'm/oy, 0 = cheklanmagan, bo'sh = ma'lumot yo'q")
    learn_months = models.PositiveSmallIntegerField(default=12, help_text="Noldan o'rganish, oy")
    skills = models.CharField(max_length=200, blank=True, help_text="Nimani o'rganish kerak")
    course_url = models.URLField(blank=True, help_text="Hamkor kurs (referral) havolasi")

    def __str__(self):
        return self.title


class SourceResult(models.Model):
    """Computed scores from one consented data source. Raw input is not stored."""
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="sources")
    source = models.CharField(max_length=20)
    scores = models.JSONField()
    extra = models.JSONField(default=dict, blank=True)
    consent_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["student", "source"]


class SkillRecord(models.Model):
    """Profile snapshot after every change: history chart and leaderboards read it."""
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name="records")
    semester = models.PositiveSmallIntegerField(default=1)
    vector = models.JSONField()
    profile = models.JSONField(default=dict, blank=True, help_text="ai_engine.Profile")
    accuracy = models.PositiveSmallIntegerField(default=10)
    top_profession = models.ForeignKey(Profession, null=True, blank=True, on_delete=models.SET_NULL)
    top_match = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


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
