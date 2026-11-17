"""Registration, login, logout, and account dashboard views."""

from django.contrib import messages
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from reviews.models import IssueReport, Review

from .forms import RegistrationForm


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            messages.success(request, "Welcome to ResiRate!")
            return redirect("accounts:dashboard")
    else:
        form = RegistrationForm()
    return render(request, "accounts/register.html", {"form": form})


@require_http_methods(["GET", "POST"])
def login(request):
    if request.user.is_authenticated:
        return redirect("accounts:dashboard")

    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            auth_login(request, form.get_user())
            if next_url and url_has_allowed_host_and_scheme(
                next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect("accounts:dashboard")
    else:
        form = AuthenticationForm(request)
    return render(
        request, "accounts/login.html", {"form": form, "next": next_url}
    )


@require_POST
def logout(request):
    auth_logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("buildings:search")


@require_GET
@login_required
def dashboard(request):
    reviews = (
        Review.objects.filter(author=request.user)
        .select_related("building")
        .prefetch_related("ratings")
    )
    issues = IssueReport.objects.filter(reporter=request.user).select_related("building")
    return render(
        request,
        "accounts/dashboard.html",
        {
            "review_count": reviews.count(),
            "issue_count": issues.count(),
            "reviews": reviews[:5],
            "issues": issues[:5],
        },
    )


@require_GET
@login_required
def my_reviews(request):
    reviews = (
        Review.objects.filter(author=request.user)
        .select_related("building")
        .prefetch_related("ratings")
    )
    return render(request, "accounts/my_reviews.html", {"reviews": reviews})


@require_GET
@login_required
def my_issues(request):
    issues = IssueReport.objects.filter(reporter=request.user).select_related("building")
    return render(request, "accounts/my_issues.html", {"issues": issues})
