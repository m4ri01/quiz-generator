from django.urls import path

from . import views


app_name = "quizzes"

urlpatterns = [
    path("generate/", views.generate, name="generate"),
    path("<int:pk>/", views.detail, name="detail"),
]
