from django.conf import settings
from django.contrib import admin
from django.http import FileResponse
from django.urls import include, path
from django.views.generic import TemplateView


def app(request):
    """The mobile app, sent as is: its JavaScript would clash with Django template syntax."""
    return FileResponse(open(settings.BASE_DIR / "webapp" / "index.html", "rb"), content_type="text/html; charset=utf-8")


urlpatterns = [
    path("", app),
    path("panel/", TemplateView.as_view(template_name="index.html")),  # earlier dashboard
    path("admin/", admin.site.urls),
    path("api/", include("accounts.urls")),
    path("api/", include("prediction.urls")),
    path("api/", include("companies.urls")),
]
