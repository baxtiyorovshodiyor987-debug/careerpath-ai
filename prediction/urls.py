from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("professions", views.ProfessionViewSet)

urlpatterns = router.urls + [
    path("professions/<int:pk>/card/", views.profession_card),
    path("sources/", views.source_config),
    path("sources/<str:key>/", views.source),
    path("interest-test/", views.interest_test),
    path("profile/", views.my_profile),
    path("predict/", views.predict),
    path("records/", views.MyRecordsView.as_view()),
    path("roadmaps/me/", views.MyRoadmapsView.as_view()),
]
