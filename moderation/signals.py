from django.db.models.signals import pre_delete
from django.dispatch import receiver
from django.utils import timezone

from reviews.models import IssueReport, Review

from .models import ContentReport


@receiver(pre_delete, sender=Review)
@receiver(pre_delete, sender=IssueReport)
def close_deleted_content_reports(sender, instance, using, **kwargs):
    field = "review" if sender is Review else "issue"
    ContentReport.objects.using(using).filter(**{field: instance}, status="pending").update(
        status="unavailable",
        resolved_at=timezone.now(),
    )
