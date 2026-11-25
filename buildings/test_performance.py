"""Opt-in local HTTP benchmark, using only Django's disposable test database.

Run with RESIRATE_LOAD_TEST=1. The external address provider is simulated;
this measures application behavior, not the provider's availability or SLA.
"""

import json
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import LiveServerTestCase

from reviews.models import IssueReport, Rating, RatingCategory, Review

from .models import Building


@skipUnless(os.getenv("RESIRATE_LOAD_TEST") == "1", "Opt-in HTTP load test")
class PrototypePerformanceTests(LiveServerTestCase):
    host = "127.0.0.1"

    def test_concurrent_workflows(self):
        # LiveServerTestCase flushes data migrations between test classes.
        if not RatingCategory.objects.exists():
            from importlib import import_module

            from django.apps import apps

            import_module("reviews.migrations.0002_seed_rating_categories").seed_categories(
                apps, None
            )
            import_module("reviews.migrations.0004_add_optional_categories").add_categories(
                apps, None
            )
        categories = list(RatingCategory.objects.all())
        user = get_user_model().objects.create_user(username="load-resident")
        buildings = Building.objects.bulk_create(
            [
                Building(address=f"{i} Load Test Street", borough="Manhattan", zip_code="10001")
                for i in range(1, 201)
            ]
        )
        for i in range(30):
            author = get_user_model().objects.create_user(username=f"seed-{i}")
            review = Review.objects.create(
                building=buildings[0], author=author, body="Representative seeded review"
            )
            Rating.objects.bulk_create(
                [Rating(review=review, category=c, score=4) for c in categories]
            )
            IssueReport.objects.create(
                building=buildings[0],
                reporter=author,
                title="Seeded issue",
                description="Representative seeded description",
                category="maintenance",
            )
        # Create a distinct authenticated cookie per worker, exercising CSRF on HTTP.
        from django.test import Client

        clients = []
        for _ in range(5):
            client = Client()
            client.force_login(user)
            client.get("/")
            clients.append(client.cookies)

        def sample(task):
            worker, iteration, kind = task
            cookies = clients[worker]
            headers = {"Cookie": "; ".join(f"{k}={v.value}" for k, v in cookies.items())}
            data = None
            if kind == "search":
                url = "/?q=Load+Test+Street"
            elif kind == "profile":
                url = f"/buildings/{buildings[0].pk}/"
            else:
                index = 1 + worker * 30 + iteration
                if kind == "review":
                    url = f"/buildings/{buildings[index].pk}/reviews/new/"
                    payload = {
                        "body": "Load test review",
                        "form-TOTAL_FORMS": len(categories),
                        "form-INITIAL_FORMS": 0,
                    }
                    for i, category in enumerate(categories):
                        payload[f"form-{i}-category"] = category.pk
                        payload[f"form-{i}-score"] = 4
                else:
                    url = f"/buildings/{buildings[0].pk}/issues/new/"
                    payload = {
                        "title": f"Load issue {worker}-{iteration}",
                        "description": "Load test submission",
                        "category": "noise",
                    }
                payload["csrfmiddlewaretoken"] = cookies["csrftoken"].value
                data = urlencode(payload).encode()
            start = time.perf_counter()
            with urlopen(
                Request(self.live_server_url + url, data=data, headers=headers), timeout=10
            ) as response:
                response.read()
                self.assertEqual(response.status, 200)
            return kind, time.perf_counter() - start

        # Follow-up profile rendering after submissions is included in timings.
        tasks = [
            (worker, iteration, kind)
            for iteration in range(12)
            for kind in ["search", "profile", "review", "issue"]
            for worker in range(5)
        ]
        with patch("buildings.views.search_addresses", return_value=[]):
            with ThreadPoolExecutor(max_workers=5) as pool:
                results = list(pool.map(sample, tasks))
        report = {
            "date": datetime.now(UTC).date().isoformat(),
            "concurrent_workers": 5,
            "buildings": 200,
            "initial_reviews": 30,
            "initial_issues": 30,
            "external_provider": "simulated immediate empty response",
            "workflows": {},
        }
        for kind in ["search", "profile", "review", "issue"]:
            values = sorted(t for k, t in results if k == kind)
            stats = {
                "samples": len(values),
                "p95_seconds": round(values[math.ceil(0.95 * len(values)) - 1], 3),
                "max_seconds": round(max(values), 3),
                "under_3_seconds": sum(t <= 3 for t in values),
            }
            report["workflows"][kind] = stats
        output = Path(settings.BASE_DIR) / "docs/verification/performance.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        for kind, stats in report["workflows"].items():
            self.assertLessEqual(stats["p95_seconds"], 3, kind)
            if kind != "search":
                self.assertLessEqual(stats["max_seconds"], 3, kind)
