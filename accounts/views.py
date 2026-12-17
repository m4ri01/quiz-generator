from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Prefetch
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache

from ai_providers.permissions import can_manage_provider
from practice.models import Attempt
from quizzes.models import Quiz


class AccountLoginView(LoginView):
    template_name = "accounts/login.html"

    def get_default_redirect_url(self):
        if can_manage_provider(self.request.user):
            return reverse("ai_providers:settings")
        return super().get_default_redirect_url()


@never_cache
@login_required
def home(request):
    if can_manage_provider(request.user):
        return redirect("ai_providers:settings")
    latest_attempt = Attempt.objects.order_by("-created_at", "-pk")[:1]
    quizzes = (
        Quiz.objects.filter(material__owner=request.user)
        .select_related("material")
        .annotate(question_count=Count("questions"))
        .order_by("-created_at", "-pk")
        .prefetch_related(
            "material__files",
            Prefetch("attempts", queryset=latest_attempt, to_attr="latest_attempts"),
        )
    )
    page = Paginator(quizzes, 10).get_page(request.GET.get("page"))
    score = Attempt.objects.filter(
        quiz__material__owner=request.user, submitted_at__isnull=False
    ).aggregate(average=Avg(100.0 * F("correct_count") / F("total_questions")))
    return render(
        request,
        "accounts/home.html",
        {
            "material_count": request.user.materials.count(),
            "quiz_page": page,
            "average_score": score["average"],
        },
    )
