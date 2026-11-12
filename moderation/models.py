from django.conf import settings
from django.db import models


class ContentReport(models.Model):
    REASONS = [
        ("abuse", "Abusive or harassing"),
        ("spam", "Spam"),
        ("misleading", "Misleading information"),
        ("privacy", "Private personal information"),
        ("other", "Other guideline violation"),
    ]
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    review = models.ForeignKey("reviews.Review", on_delete=models.SET_NULL, null=True, blank=True)
    issue = models.ForeignKey(
        "reviews.IssueReport", on_delete=models.SET_NULL, null=True, blank=True
    )
    target_kind = models.CharField(
        max_length=8, choices=[("review", "Review"), ("issue", "Issue report")]
    )
    target_id = models.PositiveBigIntegerField()
    building_address = models.CharField(max_length=255)
    content_snapshot = models.TextField()
    reason = models.CharField(max_length=12, choices=REASONS)
    comment = models.TextField(max_length=1000, blank=True)
    status = models.CharField(
        max_length=12,
        default="pending",
        choices=[
            ("pending", "Pending"),
            ("dismissed", "Dismissed"),
            ("removed", "Removed"),
            ("unavailable", "Deleted by author"),
        ],
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "pk"]
        permissions = [("moderate_content", "Can review and resolve content reports")]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "target_kind", "target_id"], name="one_report_per_user_target"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(target_kind="review", issue__isnull=True)
                    | models.Q(target_kind="issue", review__isnull=True)
                ),
                name="report_target_type",
            ),
        ]

    @property
    def target(self):
        return self.review if self.target_kind == "review" else self.issue


class ModerationAction(models.Model):
    report = models.ForeignKey(ContentReport, on_delete=models.PROTECT, related_name="actions")
    administrator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    decision = models.CharField(
        max_length=12, choices=[("dismissed", "Keep content"), ("removed", "Remove content")]
    )
    note = models.TextField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
