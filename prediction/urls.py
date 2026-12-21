from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("professions", views.ProfessionViewSet)

urlpatterns = router.urls + [
    path("predict/", views.predict),
    path("records/", views.MyRecordsView.as_view()),
    path("roadmaps/me/", views.MyRoadmapsView.as_view()),
]
