from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import DatabaseError
from django.test import Client, TestCase
from django.urls import reverse

from buildings.models import Building
from reviews.models import IssueReport, Rating, RatingCategory, Review

from .models import ContentReport, ModerationAction


class ModerationWorkflowTests(TestCase):
    def setUp(self):
        user = get_user_model()
        self.author = user.objects.create_user(username="author")
        self.reporter = user.objects.create_user(username="confidential-reporter")
        self.moderator = user.objects.create_user(username="moderator")
        self.moderator.user_permissions.add(Permission.objects.get(codename="moderate_content"))
        self.building = Building.objects.create(
            address="10 Test Street", borough="Manhattan", zip_code="10001"
        )
        self.review = Review.objects.create(
            author=self.author, building=self.building, body="Original experience"
        )
        Rating.objects.create(review=self.review, category=RatingCategory.objects.first(), score=1)
        other = Review.objects.create(
            author=self.moderator, building=self.building, body="Another experience"
        )
        Rating.objects.create(review=other, category=RatingCategory.objects.first(), score=5)
        self.issue = IssueReport.objects.create(
            reporter=self.author,
            building=self.building,
            title="Elevator stopped",
            description="Not working",
            category="elevator",
        )
        self.client.force_login(self.reporter)

    def flag(self, kind="review", target=None):
        target = target or (self.review if kind == "review" else self.issue)
        return self.client.post(
            reverse("moderation:report_" + kind, args=[target.pk]),
            {"reason": "spam", "comment": "Please investigate"},
        )

    def test_report_persistence_duplicate_protection_and_privacy(self):
        self.assertEqual(self.flag().status_code, 302)
        report = ContentReport.objects.get()
        self.assertEqual(report.reporter, self.reporter)
        self.assertEqual(report.review, self.review)
        self.assertEqual(report.content_snapshot, self.review.body)
        self.assertEqual(self.flag().status_code, 409)
        self.assertEqual(ContentReport.objects.count(), 1)
        self.client.force_login(self.author)
        response = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertNotContains(response, "confidential-reporter")
        self.assertNotContains(response, "Please investigate")
        self.assertEqual(
            self.client.get(reverse("moderation:report_detail", args=[report.pk])).status_code, 403
        )

    def test_invalid_reason_and_unauthenticated_reports(self):
        url = reverse("moderation:report_review", args=[self.review.pk])
        self.assertEqual(self.client.post(url, {"reason": "invented"}).status_code, 400)
        self.assertFalse(ContentReport.objects.exists())
        self.client.logout()
        self.assertEqual(self.client.post(url, {"reason": "spam"}).status_code, 302)

    def test_remove_review_excludes_scores_and_resolves_all_pending_reports(self):
        self.flag()
        report = ContentReport.objects.get()
        self.client.force_login(self.author)
        self.flag()
        self.client.force_login(self.moderator)
        self.assertContains(self.client.get(reverse("moderation:queue")), "2 pending reports")
        self.assertContains(
            self.client.get(reverse("moderation:report_detail", args=[report.pk])),
            "Original experience",
        )
        response = self.client.post(
            reverse("moderation:resolve_report", args=[report.pk]),
            {"decision": "removed", "note": "Spam under guidelines"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(ContentReport.objects.filter(status="pending").exists())
        action = ModerationAction.objects.get()
        self.assertEqual(action.administrator, self.moderator)
        self.assertIsNotNone(action.created_at)
        self.assertEqual(action.note, "Spam under guidelines")
        profile = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertNotContains(profile, "Original experience")
        self.assertEqual(profile.context["average_rating"], 5)
        self.assertEqual(profile.context["rating_categories"][0].average_rating, 5)
        self.assertEqual(
            self.client.post(
                reverse("moderation:resolve_report", args=[report.pk]), {"decision": "dismissed"}
            ).status_code,
            409,
        )
        self.assertEqual(ModerationAction.objects.count(), 1)

    def test_dismiss_keeps_content_and_remove_issue_hides_it(self):
        self.flag()
        self.flag("issue")
        self.client.force_login(self.moderator)
        for report in ContentReport.objects.all():
            decision = "dismissed" if report.target_kind == "review" else "removed"
            self.assertEqual(
                self.client.post(
                    reverse("moderation:resolve_report", args=[report.pk]), {"decision": decision}
                ).status_code,
                302,
            )
        response = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertContains(response, "Original experience")
        self.assertNotContains(response, "Elevator stopped")
        self.assertContains(self.client.get(reverse("moderation:queue")), "No flagged content")

    def test_author_deletion_closes_reports_preserving_snapshot(self):
        self.flag()
        report = ContentReport.objects.get()
        self.client.force_login(self.author)
        self.client.post(reverse("reviews:review_delete", args=[self.review.pk]))
        report.refresh_from_db()
        self.assertEqual(report.status, "unavailable")
        self.assertIsNone(report.review)
        self.assertEqual(report.content_snapshot, "Original experience")
        self.client.force_login(self.moderator)
        self.assertContains(self.client.get(reverse("moderation:queue")), "No flagged content")
        self.assertContains(
            self.client.get(reverse("moderation:report_detail", args=[report.pk])),
            "already deleted",
        )

    def test_all_moderation_routes_enforce_permission_and_csrf(self):
        self.flag()
        report = ContentReport.objects.get()
        for method, name, args in [
            ("get", "queue", []),
            ("get", "report_detail", [report.pk]),
            ("post", "resolve_report", [report.pk]),
        ]:
            self.assertEqual(
                getattr(self.client, method)(reverse("moderation:" + name, args=args)).status_code,
                403,
            )
        secured = Client(enforce_csrf_checks=True)
        secured.force_login(self.moderator)
        self.assertEqual(
            secured.post(
                reverse("moderation:resolve_report", args=[report.pk]), {"decision": "removed"}
            ).status_code,
            403,
        )

    def test_moderation_failure_rolls_back_hidden_state_and_report(self):
        self.flag()
        report = ContentReport.objects.get()
        self.client.force_login(self.moderator)
        with patch(
            "moderation.views.ModerationAction.objects.create",
            side_effect=DatabaseError("injected write failure"),
        ):
            response = self.client.post(
                reverse("moderation:resolve_report", args=[report.pk]), {"decision": "removed"}
            )
        self.assertEqual(response.status_code, 503)
        self.review.refresh_from_db()
        report.refresh_from_db()
        self.assertFalse(self.review.is_hidden)
        self.assertEqual(report.status, "pending")
        self.assertFalse(ModerationAction.objects.exists())
