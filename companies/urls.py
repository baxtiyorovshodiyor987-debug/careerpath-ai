from django.urls import path

from . import views

urlpatterns = [
    path("offers/next/", views.next_offer),
    path("offers/<int:pk>/apply/", views.apply),
    path("company/offers/", views.company_offers),
    path("company/candidates/", views.candidates),
]
