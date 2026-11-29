from django.core.management.base import BaseCommand

from buildings.geosearch import ThirdPartyServiceError, search_addresses
from buildings.models import Building


class Command(BaseCommand):
    help = "Fill missing map coordinates for saved buildings from NYC GeoSearch."

    def handle(self, *args, **options):
        updated = 0
        missing = 0
        buildings = Building.objects.filter(latitude__isnull=True)
        for building in buildings.iterator():
            try:
                results = search_addresses(f"{building.address} {building.borough}")
            except ThirdPartyServiceError:
                self.stderr.write(f"GeoSearch unavailable for {building}. Try again later.")
                missing += 1
                continue

            match = next(
                (
                    result for result in results
                    if result.latitude is not None
                    and result.longitude is not None
                    and self.matches(building, result)
                ),
                None,
            )
            if match is None:
                self.stderr.write(f"No verified coordinates for {building}.")
                missing += 1
                continue

            updated += Building.objects.filter(pk=building.pk, latitude__isnull=True).update(
                latitude=match.latitude, longitude=match.longitude
            )
        self.stdout.write(f"Mapped {updated} buildings. {missing} remain without coordinates.")

    @staticmethod
    def matches(building, result):
        if building.geosearch_key:
            return building.geosearch_key in (
                f"bin:{result.building_id}", f"gid:{result.provider_id}",
            )
        return (
            building.address.casefold() == result.address.casefold()
            and building.borough.casefold() == result.borough.casefold()
            and (not building.zip_code or building.zip_code == result.zip_code)
        )
