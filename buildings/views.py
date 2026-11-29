import json
import logging
from dataclasses import asdict

from django.core import signing
from django.db.models import Avg, Prefetch, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from reviews.models import Rating, RatingCategory

from .geosearch import ThirdPartyServiceError, search_addresses
from .models import Building

logger = logging.getLogger(__name__)

SALT = "buildings.address-selection.v1"


def address_suggestion(address):
    """Sign provider data so resolution never trusts client-supplied fields."""
    data = asdict(address)
    data["selection_token"] = signing.dumps(data, salt=SALT, compress=True)
    return data


def selectable_addresses(addresses):
    return [
        address_suggestion(address)
        for address in addresses
        if (
            address.provider_id
            and 0 < len(address.address) <= 255
            and address.borough in {"Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"}
            and len(address.zip_code) <= 5
            and len(address.building_id or address.provider_id) <= 251
        )
    ]


@ensure_csrf_cookie
def search(request):
    query = request.GET.get("q", "").strip()
    saved_buildings = Building.objects.annotate(
        average_rating=Avg("reviews__ratings__score", filter=Q(reviews__is_hidden=False))
    )
    buildings = saved_buildings.none()

    addresses = []
    search_error = None
    if query:
        buildings = saved_buildings.filter(address__icontains=query)[:50]
        try:
            addresses = selectable_addresses(search_addresses(query))
        except ThirdPartyServiceError as exc:
            logger.warning("GeoSearch request failed", exc_info=True)
            search_error = str(exc)

    pins = [
        {
            "address": str(building),
            "latitude": building.latitude,
            "longitude": building.longitude,
            "rating": building.average_rating,
            "url": reverse("buildings:detail", args=[building.pk]),
        }
        for building in saved_buildings.filter(latitude__isnull=False, longitude__isnull=False)
    ]

    return render(
        request,
        "buildings/search.html",
        {
            "query": query,
            "buildings": buildings,
            "pins": pins,
            "addresses": addresses,
            "search_error": search_error,
        },
    )


def detail(request, pk):
    building = get_object_or_404(Building, pk=pk)
    category_scores = dict(
        Rating.objects.filter(review__building=building, review__is_hidden=False)
        .order_by()
        .values("category_id")
        .annotate(score=Avg("score"))
        .values_list("category_id", "score")
    )
    categories = list(RatingCategory.objects.all())
    for category in categories:
        category.average_rating = category_scores.get(category.pk)
    return render(
        request,
        "buildings/detail.html",
        {
            "building": building,
            "average_rating": building.reviews.filter(is_hidden=False).aggregate(
                score=Avg("ratings__score")
            )["score"],
            "reviews": building.reviews.filter(is_hidden=False)
            .select_related("author")
            .prefetch_related(
                Prefetch(
                    "ratings",
                    queryset=Rating.objects.select_related("category").order_by(
                        "category__display_order"
                    ),
                )
            ),
            "issues": building.issue_reports.filter(is_hidden=False).order_by(
                "category", "-created_at", "-pk"
            ),
            "rating_categories": categories,
        },
    )


@require_GET
def address_suggestions(request):
    query = request.GET.get("q", "").strip()
    if len(query) > 255:
        return JsonResponse(
            {"error": "Please enter an address of 255 characters or fewer."}, status=400
        )
    if len(query) < 3:
        return JsonResponse({"suggestions": []})
    try:
        addresses = search_addresses(query, autocomplete=True)
    except ThirdPartyServiceError as exc:
        logger.warning("GeoSearch autocomplete failed", exc_info=True)
        return JsonResponse({"error": str(exc)}, status=503)
    return JsonResponse({"suggestions": selectable_addresses(addresses)})


@require_POST
def resolve_address(request):
    try:
        data = (
            json.loads(request.body) if request.content_type == "application/json" else request.POST
        )
        token = (
            data.get("selection_token") if isinstance(data, dict) or hasattr(data, "get") else None
        )
        if not isinstance(token, str) or not token or len(token) > 8192:
            raise ValueError("Invalid selection token")
        address = signing.loads(token, salt=SALT, max_age=900)
        building, created = Building.objects.from_address(address)
    except (ValueError, UnicodeDecodeError, signing.BadSignature):
        return JsonResponse(
            {"error": "Please select an address again; the selection is invalid or expired."},
            status=400,
        )
    return JsonResponse(
        {
            "building_id": building.pk,
            "created": created,
            "url": reverse("buildings:detail", args=[building.pk]),
        },
        status=201 if created else 200,
    )
