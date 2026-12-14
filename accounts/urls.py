from django.contrib.auth import views as auth_views
from django.urls import path

from .views import AccountLoginView, home


app_name = "accounts"

urlpatterns = [
    path("", home, name="home"),
    path(
        "login/",
        AccountLoginView.as_view(),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
]
