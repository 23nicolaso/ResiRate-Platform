"""Forms for account registration."""

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

User = get_user_model()


class RegistrationForm(UserCreationForm):
    """Username + password registration for the project's custom user model."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username",)
