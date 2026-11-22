"""Run browser acceptance checks against an isolated PostgreSQL test database.

Set RESIRATE_NODE and RESIRATE_NODE_MODULES to a Node executable and a package
directory containing playwright. Never seeds or changes the development DB.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.staticfiles.handlers import StaticFilesHandler  # noqa: E402
from django.db import connections  # noqa: E402
from django.test.testcases import LiveServerThread  # noqa: E402
from django.test.utils import setup_databases, teardown_databases  # noqa: E402

from buildings.geosearch import AddressResult  # noqa: E402
from buildings.models import Building  # noqa: E402
from reviews.models import Rating, RatingCategory, Review  # noqa: E402


def main():
    settings.ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]
    settings.DATABASES["default"].update(HOST="127.0.0.1", PORT="5433")
    settings.DATABASES["default"].setdefault("TEST", {})["NAME"] = "test_resirate_browser"
    connections.close_all()
    config = setup_databases(verbosity=0, interactive=False)
    server = None
    try:
        user = get_user_model()
        author = user.objects.create_user(username="fixture-author", password="Cobalt-River-4827!")
        user.objects.create_superuser(username="fixture-admin", password="Cobalt-River-4827!")
        fixtures = []
        for i in range(2):
            building = Building.objects.create(
                address=f"{11 + i} Browser Test Street", borough="Manhattan", zip_code="10001"
            )
            review = Review.objects.create(
                building=building, author=author, body="Seeded resident experience"
            )
            Rating.objects.bulk_create(
                [Rating(review=review, category=c, score=4) for c in RatingCategory.objects.all()]
            )
            fixtures.append(
                {"building": building.pk, "review": review.pk, "address": building.address}
            )
        empty = Building.objects.create(
            address="99 Empty Browser Street", borough="Queens", zip_code="11101"
        )
        fixture_path = ROOT / "docs/verification/browser-fixtures.json"
        fixture_path.parent.mkdir(parents=True, exist_ok=True)
        fixture_path.write_text(json.dumps({"buildings": fixtures, "empty": empty.pk}))
        addresses = [
            AddressResult(
                f["address"] + ", Manhattan", f["address"], "Manhattan", "10001", f"test:{i}", ""
            )
            for i, f in enumerate(fixtures)
        ]
        with patch("buildings.views.search_addresses", return_value=addresses):
            server = LiveServerThread("127.0.0.1", StaticFilesHandler, port=0)
            server.start()
            server.is_ready.wait(timeout=15)
            if server.error:
                raise server.error
            node = os.environ.get("RESIRATE_NODE", "node")
            subprocess.run(
                [node, str(ROOT / "tools/browser_check.cjs"), f"http://127.0.0.1:{server.port}"],
                check=True,
                cwd=ROOT,
            )
    finally:
        if server:
            server.terminate()
        connections.close_all()
        teardown_databases(config, verbosity=0)


if __name__ == "__main__":
    main()
