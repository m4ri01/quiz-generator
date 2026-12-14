from django.contrib import admin
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters

from .forms import OpenRouterSettingsForm
from .models import OpenRouterSettings


@admin.register(OpenRouterSettings)
class OpenRouterSettingsAdmin(admin.ModelAdmin):
    form = OpenRouterSettingsForm
    list_display = ("__str__", "vision_model", "question_model")

    def has_add_permission(self, request):
        return (
            super().has_add_permission(request)
            and not self.get_queryset(request).exists()
        )

    @method_decorator(sensitive_post_parameters("api_key"))
    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        return super().changeform_view(request, object_id, form_url, extra_context)

    def save_model(self, request, obj, form, change):
        form.save()
