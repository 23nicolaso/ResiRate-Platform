from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from buildings.models import Building

from .forms import IssueReportForm, RatingScoreForm, ReviewForm, ReviewRatingsFormSet
from .models import IssueReport, Rating, RatingCategory, Review

User = get_user_model()


class RatingCategorySeedTests(TestCase):
    def test_specification_categories_are_seeded(self):
        self.assertEqual(RatingCategory.objects.count(), 9)
        self.assertEqual(
            list(RatingCategory.objects.values_list("key", flat=True)),
            [
                "maintenance",
                "cleanliness",
                "noise",
                "management",
                "safety",
                "elevator",
                "packages",
                "parking",
                "amenities",
            ],
        )


class ReviewModelTests(TestCase):
    def setUp(self):
        self.building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )
        self.user = User.objects.create_user(username="jdoe", password="pw")

    def test_overall_rating_is_mean_of_category_scores(self):
        review = Review.objects.create(building=self.building, author=self.user)
        categories = list(RatingCategory.objects.all())
        for category, score in zip(categories, [3, 4, 3, 5, 4]):
            Rating.objects.create(review=review, category=category, score=score)

        self.assertEqual(review.overall_rating, 3.8)

    def test_overall_rating_is_none_without_ratings(self):
        review = Review.objects.create(building=self.building, author=self.user)
        self.assertIsNone(review.overall_rating)

    def test_one_review_per_author_per_building(self):
        Review.objects.create(building=self.building, author=self.user)
        with self.assertRaises(IntegrityError):
            Review.objects.create(building=self.building, author=self.user)

    def test_one_score_per_category_per_review(self):
        review = Review.objects.create(building=self.building, author=self.user)
        category = RatingCategory.objects.first()
        Rating.objects.create(review=review, category=category, score=4)
        with self.assertRaises(IntegrityError):
            Rating.objects.create(review=review, category=category, score=5)


class ReviewFormTests(TestCase):
    def test_body_over_max_length_is_rejected(self):
        form = ReviewForm(data={"body": "x" * 2001})
        self.assertFalse(form.is_valid())
        self.assertIn("body", form.errors)

    def test_blank_body_is_rejected(self):
        form = ReviewForm(data={"body": "   "})
        self.assertFalse(form.is_valid())
        self.assertIn("body", form.errors)


class RatingScoreFormTests(TestCase):
    def test_score_out_of_range_is_rejected(self):
        category = RatingCategory.objects.first()
        form = RatingScoreForm(data={"category": category.pk, "score": 6})
        self.assertFalse(form.is_valid())
        self.assertIn("score", form.errors)

    def test_score_in_range_is_valid(self):
        category = RatingCategory.objects.first()
        form = RatingScoreForm(data={"category": category.pk, "score": 3})
        self.assertTrue(form.is_valid())


class ReviewRatingsFormSetTests(TestCase):
    def _formset_data(self, scores_by_category):
        data = {"form-TOTAL_FORMS": str(len(scores_by_category)), "form-INITIAL_FORMS": "0"}
        for i, (category, score) in enumerate(scores_by_category):
            data[f"form-{i}-category"] = str(category.pk)
            data[f"form-{i}-score"] = str(score)
        return data

    def test_rejects_submission_missing_a_category(self):
        categories = list(RatingCategory.objects.all())[:4]  # omit the 5th
        data = self._formset_data([(c, 3) for c in categories])
        formset = ReviewRatingsFormSet(data=data)
        self.assertFalse(formset.is_valid())

    def test_accepts_submission_with_all_categories(self):
        categories = list(RatingCategory.objects.all())
        data = self._formset_data([(c, 3) for c in categories])
        formset = ReviewRatingsFormSet(data=data)
        self.assertTrue(formset.is_valid())


class IssueReportFormTests(TestCase):
    def test_requires_title_and_description(self):
        form = IssueReportForm(data={"title": "", "description": ""})
        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)
        self.assertIn("description", form.errors)

    def test_valid_submission(self):
        form = IssueReportForm(
            data={
                "title": "No heat",
                "description": "Heat out since Monday.",
                "category": "maintenance",
            }
        )
        self.assertTrue(form.is_valid())


class IssueReportModelTests(TestCase):
    def test_defaults_to_open_status(self):
        building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )
        user = User.objects.create_user(username="jdoe", password="pw")
        issue = IssueReport.objects.create(
            building=building, reporter=user, title="No heat", description="..."
        )
        self.assertEqual(issue.status, IssueReport.STATUS_OPEN)


class ContributionViewTests(TestCase):
    def setUp(self):
        from django.urls import reverse

        self.reverse = reverse
        self.building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )
        self.user = User.objects.create_user(username="resident")
        self.other = User.objects.create_user(username="other")
        self.review_url = reverse("reviews:review_create", args=[self.building.pk])
        self.issue_url = reverse("reviews:issue_create", args=[self.building.pk])
        self.client.force_login(self.user)

    def review_data(self):
        categories = list(RatingCategory.objects.all())
        data = {
            "body": "Good building",
            "form-TOTAL_FORMS": len(categories),
            "form-INITIAL_FORMS": 0,
        }
        for i, category in enumerate(categories):
            data[f"form-{i}-category"] = category.pk
            data[f"form-{i}-score"] = 4
        return data

    def test_create_review_renders_and_saves_ratings(self):
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["ratings_formset"].forms), 9)
        response = self.client.post(self.review_url, self.review_data())
        self.assertRedirects(response, self.reverse("buildings:detail", args=[self.building.pk]))
        review = Review.objects.get()
        self.assertEqual(review.author, self.user)
        self.assertEqual(review.ratings.count(), 9)
        self.assertEqual(review.overall_rating, 4)
        self.assertEqual(self.client.get(response.url).context["average_rating"], 4)

    def test_invalid_review_never_partially_saves(self):
        for change in [
            {"form-0-score": 6},
            {"form-TOTAL_FORMS": 4},
            {
                "form-5-category": RatingCategory.objects.first().pk,
                "form-5-score": 3,
                "form-TOTAL_FORMS": 6,
            },
            {"body": "x" * 2001},
        ]:
            data = self.review_data()
            data.update(change)
            self.assertEqual(self.client.post(self.review_url, data).status_code, 400)
            self.assertFalse(Review.objects.exists())
            self.assertFalse(Rating.objects.exists())
        self.assertEqual(self.client.post(self.review_url, {}).status_code, 400)

    def test_duplicate_review_get_opens_edit_and_post_is_conflict(self):
        self.client.post(self.review_url, self.review_data())
        review = Review.objects.get()
        self.assertRedirects(
            self.client.get(self.review_url), self.reverse("reviews:review_edit", args=[review.pk])
        )
        self.assertEqual(self.client.post(self.review_url, self.review_data()).status_code, 409)
        self.assertEqual(Review.objects.count(), 1)

    def test_review_edit_updates_all_scores_and_invalid_edit_preserves_data(self):
        self.client.post(self.review_url, self.review_data())
        review = Review.objects.get()
        url = self.reverse("reviews:review_edit", args=[review.pk])
        response = self.client.get(url)
        self.assertEqual(response.context["ratings_formset"].forms[0].initial["score"], 4)
        data = self.review_data()
        data.update({"body": "Updated", "form-0-score": 2})
        self.assertEqual(self.client.post(url, data).status_code, 302)
        data["form-0-score"] = 9
        self.assertEqual(self.client.post(url, data).status_code, 400)
        review.refresh_from_db()
        self.assertEqual(review.body, "Updated")
        self.assertEqual(review.ratings.count(), 9)
        self.assertEqual(review.overall_rating, 3.8)

    def test_issue_create_validates_fields_and_ignores_client_ownership_status(self):
        self.assertEqual(self.client.get(self.issue_url).status_code, 200)
        self.assertEqual(self.client.post(self.issue_url, {}).status_code, 400)
        self.assertFalse(IssueReport.objects.exists())
        response = self.client.post(
            self.issue_url,
            {
                "title": "No heat",
                "description": "Cold since Monday",
                "reporter": self.other.pk,
                "status": "resolved",
                "category": "maintenance",
            },
        )
        self.assertEqual(response.status_code, 302)
        issue = IssueReport.objects.get()
        self.assertEqual(issue.reporter, self.user)
        self.assertEqual(issue.status, "open")
        url = self.reverse("reviews:issue_edit", args=[issue.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(
            self.client.post(
                url,
                {
                    "title": "Updated",
                    "description": "Still cold",
                    "status": "resolved",
                    "category": "maintenance",
                },
            ).status_code,
            302,
        )
        issue.refresh_from_db()
        self.assertEqual(issue.title, "Updated")
        self.assertEqual(issue.status, "open")

    def test_only_owner_can_edit_or_delete_and_get_delete_is_read_only(self):
        self.client.post(self.review_url, self.review_data())
        review = Review.objects.get()
        issue = IssueReport.objects.create(
            building=self.building, reporter=self.user, title="Heat", description="Cold"
        )
        for kind, obj in [("review", review), ("issue", issue)]:
            delete_url = self.reverse(f"reviews:{kind}_delete", args=[obj.pk])
            self.assertEqual(self.client.get(delete_url).status_code, 200)
            self.assertTrue(type(obj).objects.filter(pk=obj.pk).exists())
            self.client.force_login(self.other)
            for action in ["edit", "delete"]:
                url = self.reverse(f"reviews:{kind}_{action}", args=[obj.pk])
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, {}).status_code, 403)
            self.client.force_login(self.user)
            self.assertEqual(self.client.post(delete_url).status_code, 302)
            self.assertFalse(type(obj).objects.filter(pk=obj.pk).exists())
        self.assertFalse(Rating.objects.exists())

    def test_contribution_routes_require_login_and_reject_unsupported_methods(self):
        urls = [self.review_url, self.issue_url]
        for route in ["review_edit", "review_delete", "issue_edit", "issue_delete"]:
            urls.append(self.reverse("reviews:" + route, args=[999]))
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302)
            self.assertEqual(self.client.post(url, {}).status_code, 302)
            self.assertEqual(self.client.put(url).status_code, 405)
        self.client.force_login(self.user)
        for route in ["reviews:review_create", "reviews:issue_create"]:
            self.assertEqual(self.client.get(self.reverse(route, args=[999])).status_code, 404)
