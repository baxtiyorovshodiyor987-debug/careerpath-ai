from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("", TemplateView.as_view(template_name="index.html")),
    path("admin/", admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/", include("prediction.urls")),
    path("api/", include("companies.urls")),
]
