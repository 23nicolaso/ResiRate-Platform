"""Read-only live provider smoke check; no resident data or database changes."""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from buildings.geosearch import ThirdPartyServiceError, search_addresses  # noqa: E402

samples = []
for query in ["120 Broadway Manhattan", "87 White Street Manhattan"]:
    start = time.perf_counter()
    sample = {"query": query}
    try:
        sample["matches"] = len(search_addresses(query))
        sample["status"] = "ok"
    except ThirdPartyServiceError as exc:
        sample.update(status="unavailable", message=str(exc))
    sample["seconds"] = round(time.perf_counter() - start, 3)
    samples.append(sample)
result = {
    "checked_at": datetime.now(timezone.utc).isoformat(),
    "samples": samples,
    "limitation": "Read-only live smoke check; not a load test or availability guarantee.",
}
output = ROOT / "docs/verification/address-provider.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
