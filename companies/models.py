from django.conf import settings
from django.db import models

from accounts.models import StudentProfile


class Company(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="company")
    name = models.CharField(max_length=150)
    verified = models.BooleanField(default=False, help_text="Admin tasdiqlagandan keyin e'lon va nomzodlar ochiladi")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class JobOffer(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="offers")
    category = models.CharField(max_length=60, help_text="Soha: IT, Tibbiyot, ...")
    title = models.CharField(max_length=200)
    quota = models.PositiveSmallIntegerField(default=1)
    min_probability = models.PositiveSmallIntegerField(default=20, help_text="Sohaga ehtimoli shundan yuqorilarga ko'rsatiladi, %")
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.company}: {self.title}"


class OfferView(models.Model):
    """Each offer is shown to a student once; applying shares the profile with the company."""
    offer = models.ForeignKey(JobOffer, on_delete=models.CASCADE, related_name="views")
    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE)
    applied = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["offer", "student"]
