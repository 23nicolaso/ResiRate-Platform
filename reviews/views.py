from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from buildings.models import Building

from .forms import IssueReportForm, ReviewForm, ReviewRatingsFormSet
from .models import IssueReport, Rating, Review


def _review_form(request, building, review=None):
    data = request.POST if request.method == "POST" else None
    form = ReviewForm(data, instance=review)
    initial = ReviewRatingsFormSet.required_initial()
    if review:
        scores = dict(review.ratings.values_list("category_id", "score"))
        for row in initial:
            row["score"] = scores.get(row["category"])
    ratings = ReviewRatingsFormSet(data, initial=initial)
    status = 200
    if request.method == "POST":
        form_valid = form.is_valid()
        ratings_valid = ratings.is_valid()
        if form_valid and ratings_valid:
            try:
                with transaction.atomic():
                    saved = form.save(commit=False)
                    if review is not None:
                        current = get_object_or_404(
                            Review.objects.select_for_update(), pk=review.pk
                        )
                        saved.is_hidden = current.is_hidden
                    saved.building = building
                    saved.author = request.user
                    saved.save()
                    saved.ratings.all().delete()
                    Rating.objects.bulk_create(
                        [
                            Rating(review=saved, category=row["category"], score=row["score"])
                            for row in ratings.cleaned_data
                        ]
                    )
            except IntegrityError:
                if (
                    review is not None
                    or not Review.objects.filter(building=building, author=request.user).exists()
                ):
                    raise
                form.add_error(
                    None, "You have already reviewed this building. Edit it from My account."
                )
                status = 409
            except DatabaseError:
                form.add_error(
                    None, "Your review could not be saved. No changes were made. Please try again."
                )
                status = 503
            else:
                messages.success(request, "Your review has been saved.")
                return redirect("buildings:detail", pk=building.pk)
        else:
            status = 400
    return render(
        request,
        "reviews/review_form.html",
        {
            "building": building,
            "review": review,
            "form": form,
            "ratings_formset": ratings,
        },
        status=status,
    )


@require_http_methods(["GET", "POST"])
@login_required
def review_create(request, building_pk):
    building = get_object_or_404(Building, pk=building_pk)
    existing = Review.objects.filter(building=building, author=request.user).first()
    if existing:
        if request.method == "GET":
            return redirect("reviews:review_edit", pk=existing.pk)
        form = ReviewForm(request.POST)
        form.is_valid()
        form.add_error(None, "You have already reviewed this building. Edit it from My account.")
        return render(
            request,
            "reviews/review_form.html",
            {
                "building": building,
                "form": form,
                "ratings_formset": ReviewRatingsFormSet(request.POST),
            },
            status=409,
        )
    return _review_form(request, building)


@require_http_methods(["GET", "POST"])
@login_required
def review_edit(request, pk):
    review = get_object_or_404(Review.objects.select_related("building"), pk=pk)
    if review.author_id != request.user.pk:
        raise PermissionDenied
    return _review_form(request, review.building, review)


@require_http_methods(["GET", "POST"])
@login_required
def review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk)
    if review.author_id != request.user.pk:
        raise PermissionDenied
    if request.method == "POST":
        building_pk = review.building_id
        try:
            with transaction.atomic():
                review = get_object_or_404(Review.objects.select_for_update(), pk=pk)
                review.delete()
        except DatabaseError:
            messages.error(request, "Your review could not be deleted. Please try again.")
            return render(
                request, "reviews/review_confirm_delete.html", {"review": review}, status=503
            )
        messages.success(request, "Your review has been deleted.")
        return redirect("buildings:detail", pk=building_pk)
    return render(request, "reviews/review_confirm_delete.html", {"review": review})


def _issue_form(request, building, issue=None):
    form = IssueReportForm(request.POST if request.method == "POST" else None, instance=issue)
    status = 400 if request.method == "POST" else 200
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save(commit=False)
                if issue is not None:
                    current = get_object_or_404(
                        IssueReport.objects.select_for_update(), pk=issue.pk
                    )
                    saved.is_hidden = current.is_hidden
                saved.building = building
                saved.reporter = request.user
                saved.save()
        except DatabaseError:
            form.add_error(
                None,
                "Your issue report could not be saved. No changes were made. Please try again.",
            )
            status = 503
        else:
            messages.success(request, "Your issue report has been saved.")
            return redirect("buildings:detail", pk=building.pk)
    return render(
        request,
        "reviews/issue_form.html",
        {
            "building": building,
            "issue": issue,
            "form": form,
        },
        status=status,
    )


@require_http_methods(["GET", "POST"])
@login_required
def issue_create(request, building_pk):
    return _issue_form(request, get_object_or_404(Building, pk=building_pk))


@require_http_methods(["GET", "POST"])
@login_required
def issue_edit(request, pk):
    issue = get_object_or_404(IssueReport.objects.select_related("building"), pk=pk)
    if issue.reporter_id != request.user.pk:
        raise PermissionDenied
    return _issue_form(request, issue.building, issue)


@require_http_methods(["GET", "POST"])
@login_required
def issue_delete(request, pk):
    issue = get_object_or_404(IssueReport, pk=pk)
    if issue.reporter_id != request.user.pk:
        raise PermissionDenied
    if request.method == "POST":
        building_pk = issue.building_id
        try:
            with transaction.atomic():
                issue = get_object_or_404(IssueReport.objects.select_for_update(), pk=pk)
                issue.delete()
        except DatabaseError:
            messages.error(request, "Your issue report could not be deleted. Please try again.")
            return render(
                request, "reviews/issue_confirm_delete.html", {"issue": issue}, status=503
            )
        messages.success(request, "Your issue report has been deleted.")
        return redirect("buildings:detail", pk=building_pk)
    return render(request, "reviews/issue_confirm_delete.html", {"issue": issue})
