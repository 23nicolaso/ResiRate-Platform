from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_GET, require_http_methods


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username",)


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        auth_login(request, form.save())
        messages.success(request, "Your account has been created.")
        return redirect("accounts:dashboard")
    return render(request, "accounts/register.html", {"form": form})


login = LoginView.as_view(template_name="accounts/login.html")
logout = LogoutView.as_view(next_page=reverse_lazy("buildings:search"))


@require_GET
@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html", {
        "review_count": request.user.reviews.count(),
        "issue_count": request.user.issue_reports.count(),
    })


@require_GET
@login_required
def my_reviews(request):
    return render(request, "accounts/my_reviews.html", {
        "reviews": request.user.reviews.select_related("building"),
    })


@require_GET
@login_required
def my_issues(request):
    return render(request, "accounts/my_issues.html", {
        "issues": request.user.issue_reports.select_related("building"),
    })
