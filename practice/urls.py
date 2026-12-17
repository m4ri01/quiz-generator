from django.urls import path

from . import views


app_name = "practice"

urlpatterns = [
    path("quizzes/<int:quiz_id>/start/", views.start, name="start"),
    path("<int:pk>/", views.work, name="work"),
    path("<int:pk>/result/", views.result, name="result"),
    path("<int:pk>/questions/<int:question_id>/explain/", views.explain, name="explain"),
]
