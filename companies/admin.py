from django.contrib import admin

from .models import Company, JobOffer, OfferView

admin.site.register(Company, list_display=["name", "owner", "verified"], list_filter=["verified"])
admin.site.register(JobOffer, list_display=["title", "company", "category", "quota", "active"], list_filter=["category", "active"])
admin.site.register(OfferView, list_display=["offer", "student", "applied", "created_at"])
