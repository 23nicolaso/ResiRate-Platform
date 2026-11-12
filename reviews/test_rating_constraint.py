from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from buildings.models import Building
from reviews.models import Rating, RatingCategory, Review

User = get_user_model()


class RatingConstraintTests(TestCase):
    def test_database_enforces_score_bounds_without_model_validation(self):
        building = Building.objects.create(
            address="1 Main St", borough="Manhattan", zip_code="10001"
        )
        user = User.objects.create_user(username="rating-author")
        review = Review.objects.create(building=building, author=user)
        category = RatingCategory.objects.first()

        for score in (0, 6):
            with self.subTest(score=score):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Rating.objects.create(review=review, category=category, score=score)

        for score in (1, 5):
            with self.subTest(score=score):
                rating = Rating.objects.create(review=review, category=category, score=score)
                self.assertEqual(rating.score, score)
                rating.delete()
