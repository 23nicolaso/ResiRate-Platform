from django.test import SimpleTestCase
from django.urls import reverse


class PlaceholderRouteTests(SimpleTestCase):
    # Only moderation remains scaffolded and must not access data yet.
    routes = [
        ("moderation:report_review", {"pk": 1}, ["get", "post"]),
        ("moderation:report_issue", {"pk": 1}, ["get", "post"]),
        ("moderation:queue", {}, ["get"]),
        ("moderation:report_detail", {"pk": 1}, ["get"]),
        ("moderation:resolve_report", {"pk": 1}, ["post"]),
    ]

    def test_stubs_are_explicit_and_reject_unsupported_methods(self):
        for name, kwargs, allowed in self.routes:
            url = reverse(name, kwargs=kwargs)
            for method in ["get", "post", "put", "patch", "delete"]:
                with self.subTest(route=name, method=method):
                    response = getattr(self.client, method)(url)
                    if method in allowed:
                        self.assertEqual(response.status_code, 501)
                        self.assertEqual(response.json()["status"], "not_implemented")
                    else:
                        self.assertEqual(response.status_code, 405)
