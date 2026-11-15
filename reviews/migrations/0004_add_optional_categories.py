from django.db import migrations


def add_categories(apps, schema_editor):
    category = apps.get_model("reviews", "RatingCategory")
    for order, (key, label) in enumerate(
        [
            ("elevator", "Elevator Reliability"),
            ("packages", "Package & Mail Services"),
            ("parking", "Parking"),
            ("amenities", "Building Amenities"),
        ],
        start=6,
    ):
        category.objects.get_or_create(
            key=key, defaults={"label": label, "display_order": order, "allows_na": True}
        )


class Migration(migrations.Migration):
    dependencies = [("reviews", "0003_issuereport_category_issuereport_is_hidden_and_more")]
    # Preserve historical scores and categories on rollback; removing a category
    # could destroy user ratings collected after this migration.
    operations = [migrations.RunPython(add_categories, migrations.RunPython.noop)]
