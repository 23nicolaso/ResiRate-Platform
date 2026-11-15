from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Count, F, Window
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from reviews.models import IssueReport, Review

from .forms import ContentReportForm, ResolutionForm
from .models import ContentReport, ModerationAction


def _report(request, pk, kind):
    model = Review if kind == "review" else IssueReport
    target = get_object_or_404(model.objects.select_related("building"), pk=pk, is_hidden=False)
    form = ContentReportForm(request.POST if request.method == "POST" else None)
    status = 200
    if request.method == "POST":
        if form.is_valid():
            try:
                with transaction.atomic():
                    target = get_object_or_404(
                        model.objects.select_for_update(), pk=pk, is_hidden=False
                    )
                    report = form.save(commit=False)
                    report.reporter = request.user
                    report.target_kind = kind
                    report.target_id = target.pk
                    setattr(report, kind, target)
                    report.building_address = target.building.address
                    report.content_snapshot = (
                        target.body
                        if kind == "review"
                        else target.title + "\n" + target.description
                    )
                    report.save()
            except IntegrityError:
                if not ContentReport.objects.filter(
                    reporter=request.user, target_kind=kind, target_id=pk
                ).exists():
                    raise
                form.add_error(None, "You have already reported this content.")
                status = 409
            except DatabaseError:
                form.add_error(None, "Your report could not be saved. Please try again.")
                status = 503
            else:
                messages.success(
                    request,
                    "Your report has been sent to the moderators. Your identity is private.",
                )
                return redirect("buildings:detail", pk=target.building_id)
        else:
            status = 400
    return render(
        request, "moderation/report_form.html", {"form": form, "target": target}, status=status
    )


@require_http_methods(["GET", "POST"])
@login_required
def report_review(request, pk):
    return _report(request, pk, "review")


@require_http_methods(["GET", "POST"])
@login_required
def report_issue(request, pk):
    return _report(request, pk, "issue")


@require_GET
@login_required
@permission_required("moderation.moderate_content", raise_exception=True)
def queue(request):
    reports = ContentReport.objects.filter(status="pending").annotate(
        report_count=Window(Count("pk"), partition_by=[F("target_kind"), F("target_id")]),
    )
    return render(request, "moderation/queue.html", {"reports": reports})


@require_GET
@login_required
@permission_required("moderation.moderate_content", raise_exception=True)
def report_detail(request, pk):
    report = get_object_or_404(ContentReport.objects.select_related("review", "issue"), pk=pk)
    return _detail(request, report, ResolutionForm())


def _detail(request, report, form, status=200):
    related = ContentReport.objects.filter(
        target_kind=report.target_kind, target_id=report.target_id
    )
    return render(
        request,
        "moderation/detail.html",
        {
            "report": report,
            "related_reports": related,
            "actions": ModerationAction.objects.filter(report__in=related).select_related(
                "administrator"
            ),
            "form": form,
        },
        status=status,
    )


@require_POST
@login_required
@permission_required("moderation.moderate_content", raise_exception=True)
def resolve_report(request, pk):
    report = get_object_or_404(ContentReport, pk=pk)
    form = ResolutionForm(request.POST)
    if not form.is_valid():
        return _detail(request, report, form, 400)
    try:
        with transaction.atomic():
            # Both reporting and resolution lock the target before its reports.
            model = Review if report.target_kind == "review" else IssueReport
            target = model.objects.select_for_update().filter(pk=report.target_id).first()
            report = ContentReport.objects.select_for_update().get(pk=pk)
            if report.status != "pending":
                form.add_error(None, "This report has already been resolved.")
                return _detail(request, report, form, 409)
            if target is None:
                ContentReport.objects.filter(
                    target_kind=report.target_kind, target_id=report.target_id, status="pending"
                ).update(status="unavailable", resolved_at=timezone.now())
                messages.info(request, "The author has already deleted this content.")
            else:
                decision = form.cleaned_data["decision"]
                if decision == "removed":
                    target.is_hidden = True
                    target.save(update_fields=["is_hidden"])
                ModerationAction.objects.create(
                    report=report,
                    administrator=request.user,
                    decision=decision,
                    note=form.cleaned_data["note"],
                )
                ContentReport.objects.filter(
                    target_kind=report.target_kind, target_id=report.target_id, status="pending"
                ).update(status=decision, resolved_at=timezone.now())
                messages.success(request, "The moderation decision has been saved.")
    except DatabaseError:
        form.add_error(None, "The decision could not be saved. Please try again.")
        return _detail(request, report, form, 503)
    return redirect("moderation:queue")
