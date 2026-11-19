from django.db import DatabaseError
from django.test import RequestFactory, SimpleTestCase
from django.urls import reverse

from .middleware import DatabaseUnavailableMiddleware


class ModerationRouteTests(SimpleTestCase):
    routes = [
        ("moderation:report_review", {"pk": 1}, ["get", "post"]),
        ("moderation:report_issue", {"pk": 1}, ["get", "post"]),
        ("moderation:queue", {}, ["get"]),
        ("moderation:report_detail", {"pk": 1}, ["get"]),
        ("moderation:resolve_report", {"pk": 1}, ["post"]),
    ]

    def test_login_required_and_unsupported_methods_rejected(self):
        for name, kwargs, allowed in self.routes:
            url = reverse(name, kwargs=kwargs)
            for method in ["get", "post", "put", "patch", "delete"]:
                with self.subTest(route=name, method=method):
                    response = getattr(self.client, method)(url)
                    if method in allowed:
                        self.assertEqual(response.status_code, 302)
                        self.assertIn("/accounts/login/", response.url)
                    else:
                        self.assertEqual(response.status_code, 405)

    def test_database_outage_has_safe_response_without_database_access(self):
        middleware = DatabaseUnavailableMiddleware(lambda request: None)
        response = middleware.process_exception(
            RequestFactory().get("/"), DatabaseError("private connection details")
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Retry-After"], "30")
        self.assertNotIn(b"private connection", response.content)
        self.assertIsNone(
            middleware.process_exception(RequestFactory().get("/"), ValueError("unrelated"))
        )
