from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.test import TestCase
from django.urls import reverse

from buildings.geosearch import ThirdPartyServiceError
from buildings.models import Building

from .forms import IssueReportForm, ReviewForm
from .models import IssueReport, Rating, RatingCategory, Review


class RequirementsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="resident")
        self.building = Building.objects.create(
            address="11 Test Street", borough="Manhattan", zip_code="10001"
        )
        self.client.force_login(self.user)
        self.url = reverse("reviews:review_create", args=[self.building.pk])

    def data(self, score=4):
        categories = list(RatingCategory.objects.all())
        data = {
            "body": "Living experience",
            "floor_band": "middle",
            "orientation": "courtyard",
            "form-TOTAL_FORMS": len(categories),
            "form-INITIAL_FORMS": 0,
        }
        for i, category in enumerate(categories):
            data[f"form-{i}-category"] = category.pk
            data[f"form-{i}-score"] = "" if category.allows_na else score
        return data

    def test_apartment_context_and_na_scores_round_trip_without_affecting_average(self):
        self.assertEqual(self.client.post(self.url, self.data()).status_code, 302)
        review = Review.objects.get()
        self.assertEqual(review.ratings.filter(score__isnull=True).count(), 4)
        self.assertEqual(review.overall_rating, 4)
        response = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertContains(response, "Middle floors")
        self.assertContains(response, "Courtyard facing")
        optional = [c for c in response.context["rating_categories"] if c.allows_na]
        self.assertTrue(all(c.average_rating is None for c in optional))
        data = self.data()
        data.update(floor_band="", orientation="")
        self.client.post(reverse("reviews:review_edit", args=[review.pk]), data)
        review.refresh_from_db()
        self.assertEqual(review.floor_band, "")
        self.assertFalse(ReviewForm(data={"floor_band": "Apt 4B"}).is_valid())

    def test_required_category_cannot_be_na_and_issue_category_is_validated(self):
        data = self.data()
        data["form-0-score"] = ""
        self.assertEqual(self.client.post(self.url, data).status_code, 400)
        self.assertFalse(Review.objects.exists())
        for category in ["", "unknown"]:
            self.assertFalse(
                IssueReportForm(
                    data={"title": "Heat", "description": "Cold", "category": category}
                ).is_valid()
            )

    def test_review_and_rating_failures_rollback_create_and_edit(self):
        with patch(
            "reviews.views.Rating.objects.bulk_create",
            side_effect=DatabaseError("injected failure"),
        ):
            response = self.client.post(self.url, self.data())
        self.assertEqual(response.status_code, 503)
        self.assertFalse(Review.objects.exists())
        self.assertFalse(Rating.objects.exists())
        self.client.post(self.url, self.data())
        review = Review.objects.get()
        data = self.data(1)
        data["body"] = "Changed"
        with patch(
            "reviews.views.Rating.objects.bulk_create",
            side_effect=DatabaseError("injected failure"),
        ):
            response = self.client.post(reverse("reviews:review_edit", args=[review.pk]), data)
        self.assertEqual(response.status_code, 503)
        review.refresh_from_db()
        self.assertEqual(review.body, "Living experience")
        self.assertEqual(review.overall_rating, 4)
        self.assertEqual(review.ratings.count(), 9)

    def test_issue_failure_preserves_existing_record(self):
        issue = IssueReport.objects.create(
            building=self.building,
            reporter=self.user,
            category="maintenance",
            title="Heat",
            description="Cold",
        )
        with patch(
            "reviews.models.IssueReport.save", side_effect=DatabaseError("injected failure")
        ):
            response = self.client.post(
                reverse("reviews:issue_edit", args=[issue.pk]),
                {"category": "noise", "title": "Changed", "description": "Changed"},
            )
        self.assertEqual(response.status_code, 503)
        issue.refresh_from_db()
        self.assertEqual(issue.title, "Heat")
        self.assertEqual(issue.category, "maintenance")

    def test_hidden_review_edit_does_not_restore_public_visibility(self):
        self.client.post(self.url, self.data())
        review = Review.objects.get()
        Review.objects.filter(pk=review.pk).update(is_hidden=True)
        self.client.post(reverse("reviews:review_edit", args=[review.pk]), self.data(5))
        response = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertNotContains(response, "Living experience")
        self.assertIsNone(response.context["average_rating"])

    def test_review_rejects_labelled_unit_numbers(self):
        response = self.client.post(self.url, self.data() | {"body": "I live in apartment #12B."})
        self.assertContains(response, "Remove the exact apartment or unit number", status_code=400)
        self.assertFalse(Review.objects.exists())

    def test_public_profile_redacts_legacy_unit_numbers_and_hides_login_name(self):
        self.client.post(self.url, self.data())
        Review.objects.update(body="Noise in Apt. 12B")
        IssueReport.objects.create(
            building=self.building,
            reporter=self.user,
            title="Unit 19C leak",
            description="Water from suite 20D",
        )
        self.client.logout()
        response = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertNotContains(response, "12B")
        self.assertNotContains(response, "19C")
        self.assertNotContains(response, "20D")
        self.assertNotContains(response, ">" + self.user.username + " ?")
        self.assertContains(response, "[unit omitted]", count=3)

    def test_script_input_is_escaped_and_issue_dates_categories_display(self):
        self.client.post(self.url, self.data() | {"body": "<script>alert('x')</script>"})
        IssueReport.objects.create(
            building=self.building,
            reporter=self.user,
            category="elevator",
            title="Stopped",
            description="No service",
        )
        response = self.client.get(reverse("buildings:detail", args=[self.building.pk]))
        self.assertNotContains(response, "<script>alert")
        self.assertContains(response, "&lt;script&gt;")
        self.assertContains(response, "Elevators")
        self.assertContains(response, "datetime=")

    @patch("buildings.views.search_addresses", return_value=[])
    def test_search_ratings_and_no_results(self, lookup):
        self.client.post(self.url, self.data())
        response = self.client.get("/", {"q": "Test Street"})
        self.assertContains(response, "Overall: 4.0/5")
        self.assertContains(self.client.get("/", {"q": "does not exist"}), "No results found")

    @patch(
        "buildings.views.search_addresses",
        side_effect=ThirdPartyServiceError("Address search is temporarily unavailable."),
    )
    def test_external_failure_preserves_local_results_and_profile(self, lookup):
        response = self.client.get("/", {"q": "Test Street"})
        self.assertContains(response, "11 Test Street")
        self.assertContains(response, "temporarily unavailable")
        self.assertEqual(
            self.client.get(reverse("buildings:detail", args=[self.building.pk])).status_code, 200
        )

    def test_policy_pages_and_links(self):
        for name in ["terms", "guidelines"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertContains(self.client.get(self.url), reverse("guidelines"))
