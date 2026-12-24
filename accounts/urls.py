from django.urls import path

from . import views

urlpatterns = [
    path("auth/register/", views.register),
    path("auth/login/", views.login),
    path("auth/telegram/", views.telegram_login),
    path("auth/guest/", views.guest),
    path("users/me/", views.MeView.as_view()),
]
