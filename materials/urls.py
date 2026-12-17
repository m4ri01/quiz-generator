from django.urls import path

from .views import confirm_delete_material, edit_material, upload_material


app_name = "materials"

urlpatterns = [
    path("upload/", upload_material, name="upload"),
    path("<int:pk>/edit/", edit_material, name="edit"),
    path("<int:pk>/delete/", confirm_delete_material, name="delete"),
]
