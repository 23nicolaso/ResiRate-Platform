from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from buildings.models import Building
from reviews.models import IssueReport, Review

User = get_user_model()


class AccountFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="resident", password="safe-test-password")

    def test_registration_creates_authenticated_user(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "newresident", "password1": "safe-test-password",
            "password2": "safe-test-password",
        })
        self.assertRedirects(response, reverse("accounts:dashboard"))
        self.assertTrue(User.objects.get(username="newresident").check_password("safe-test-password"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_registration_rejects_duplicate_username_and_weak_password(self):
        response = self.client.post(reverse("accounts:register"), {
            "username": "resident", "password1": "123", "password2": "123",
        })
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_login_and_return_to_requested_page(self):
        target = reverse("accounts:my_reviews")
        self.assertRedirects(self.client.get(target), reverse("accounts:login") + "?next=" + target)
        response = self.client.post(reverse("accounts:login"), {
            "username": "resident", "password": "safe-test-password", "next": target,
        })
        self.assertRedirects(response, target)

    def test_login_rejects_bad_password_and_external_redirect(self):
        response = self.client.post(reverse("accounts:login"), {
            "username": "resident", "password": "wrong",
        })
        self.assertTrue(response.context["form"].errors)
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(reverse("accounts:login"), {
            "username": "resident", "password": "safe-test-password",
            "next": "https://example.com/",
        })
        self.assertRedirects(response, reverse("accounts:dashboard"))

    def test_logout_requires_post_and_clears_session(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), reverse("buildings:search"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_csrf_is_required_for_logout(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(reverse("accounts:logout")).status_code, 403)

    def test_account_pages_require_login_and_only_show_own_contributions(self):
        for route in ["dashboard", "my_reviews", "my_issues"]:
            self.assertEqual(self.client.get(reverse("accounts:" + route)).status_code, 302)
        building = Building.objects.create(address="1 Main St", borough="Manhattan", zip_code="10001")
        other = User.objects.create_user(username="other")
        mine = Review.objects.create(building=building, author=self.user, body="My review")
        Review.objects.create(building=building, author=other, body="Private account listing")
        issue = IssueReport.objects.create(building=building, reporter=self.user, title="Heat", description="Cold")
        IssueReport.objects.create(building=building, reporter=other, title="Other", description="Other")
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:dashboard"))
        self.assertEqual(response.context["review_count"], 1)
        self.assertEqual(response.context["issue_count"], 1)
        response = self.client.get(reverse("accounts:my_reviews"))
        self.assertEqual(list(response.context["reviews"]), [mine])
        response = self.client.get(reverse("accounts:my_issues"))
        self.assertEqual(list(response.context["issues"]), [issue])
