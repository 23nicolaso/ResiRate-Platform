from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from buildings.models import Building
from reviews.models import IssueReport, Review

User = get_user_model()

PASSWORD = "ComplexPass123!"


class RegisterViewTests(TestCase):
    def test_get_renders_form(self):
        response = self.client.get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/register.html")

    def test_register_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newuser",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:dashboard"))
        user = User.objects.get(username="newuser")
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))

    def test_register_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "newuser",
                "password1": PASSWORD,
                "password2": "DifferentPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="newuser").exists())


class LoginViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="jdoe", password=PASSWORD)

    def test_login_redirects_to_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "jdoe", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:dashboard"))
        self.assertEqual(self.client.session["_auth_user_id"], str(self.user.pk))

    def test_login_honours_safe_next(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "jdoe",
                "password": PASSWORD,
                "next": reverse("accounts:my_reviews"),
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:my_reviews"))

    def test_login_ignores_external_next(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "jdoe",
                "password": PASSWORD,
                "next": "https://example.com/phish",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("accounts:dashboard"))

    def test_login_rejects_bad_password(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "jdoe", "password": "wrong"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)


class LogoutViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="jdoe", password=PASSWORD)

    def test_logout_is_post_only(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 405)

    def test_logout_clears_the_session(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("buildings:search"))
        self.assertNotIn("_auth_user_id", self.client.session)


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="jdoe", password=PASSWORD)
        self.building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )

    def test_requires_login(self):
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_shows_counts_and_recent_items(self):
        Review.objects.create(
            building=self.building, author=self.user, body="Quiet and clean."
        )
        IssueReport.objects.create(
            building=self.building,
            reporter=self.user,
            title="No heat",
            description="Heat out since Monday.",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["review_count"], 1)
        self.assertEqual(response.context["issue_count"], 1)
        self.assertContains(response, "1 Main St")
        self.assertContains(response, "No heat")


class MyReviewsViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="jdoe", password=PASSWORD)
        self.other = User.objects.create_user(username="other", password=PASSWORD)
        self.building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )

    def test_lists_only_the_signed_in_users_reviews(self):
        Review.objects.create(
            building=self.building, author=self.user, body="My own review."
        )
        Review.objects.create(
            building=self.building, author=self.other, body="Someone else's."
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:my_reviews"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My own review.")
        self.assertNotContains(response, "Someone else's.")


class MyIssuesViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="jdoe", password=PASSWORD)
        self.other = User.objects.create_user(username="other", password=PASSWORD)
        self.building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )

    def test_lists_only_the_signed_in_users_issues(self):
        IssueReport.objects.create(
            building=self.building,
            reporter=self.user,
            title="My issue",
            description="Mine.",
        )
        IssueReport.objects.create(
            building=self.building,
            reporter=self.other,
            title="Their issue",
            description="Theirs.",
        )
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:my_issues"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My issue")
        self.assertNotContains(response, "Their issue")
