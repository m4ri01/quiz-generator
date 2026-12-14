from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.urls import reverse

from ai_providers.permissions import can_manage_provider


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"

    def get_default_redirect_url(self):
        if can_manage_provider(self.request.user):
            return reverse("ai_providers:settings")
        return super().get_default_redirect_url()


@login_required
def home(request):
    if can_manage_provider(request.user):
        return redirect("ai_providers:settings")
    return render(request, "accounts/home.html")
