"""Validation schemas for review and issue report submissions.

These Forms play the role Pydantic schemas would in a FastAPI service: they
define and validate the shape of incoming request data before it touches
the database. Views use these forms for browser submissions.
"""

from django import forms

from .models import MAX_SCORE, MIN_SCORE, IssueReport, RatingCategory, Review
from .privacy import validate_public_text


class ReviewForm(forms.ModelForm):
    """Validates the free-text portion of a review submission."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["body"].required = True
        self.fields["body"].validators.append(validate_public_text)

    class Meta:
        model = Review
        fields = ["body", "floor_band", "orientation"]
        help_texts = {
            "body": "Describe your experience. Do not include exact apartment numbers or private personal information.",
            "floor_band": "Optional approximate floor range. Do not provide an apartment number.",
            "orientation": "Optional general direction or outlook.",
        }
        widgets = {
            "body": forms.Textarea(attrs={"rows": 4, "maxlength": 2000}),
        }


class RatingScoreForm(forms.Form):
    """Validates a single category's score within a review submission."""

    category = forms.ModelChoiceField(queryset=RatingCategory.objects.all())
    score = forms.TypedChoiceField(
        choices=[
            ("", "Choose a score"),
            *[(str(n), str(n)) for n in range(MIN_SCORE, MAX_SCORE + 1)],
        ],
        coerce=int,
        empty_value=None,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        category_id = (
            self.data.get(self.add_prefix("category"))
            if self.is_bound
            else self.initial.get("category")
        )
        category = (
            RatingCategory.objects.filter(pk=category_id).first()
            if str(category_id).isdigit()
            else None
        )
        if category and category.allows_na:
            self.fields["score"].choices = [
                ("", "Not applicable / no experience"),
                *[(str(n), str(n)) for n in range(MIN_SCORE, MAX_SCORE + 1)],
            ]
            self.fields["score"].required = False


class ReviewRatingsFormSet(forms.formset_factory(RatingScoreForm, extra=0)):
    """One RatingScoreForm per existing RatingCategory.

    A review submission must supply a score for every category currently
    defined in RatingCategory -- partial rating sets are rejected.
    """

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs["empty_permitted"] = False
        return kwargs

    @classmethod
    def required_initial(cls):
        return [{"category": category.pk} for category in RatingCategory.objects.all()]

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        submitted = [
            form.cleaned_data["category"].pk
            for form in self.forms
            if form.cleaned_data.get("category")
        ]
        if len(submitted) != len(set(submitted)):
            raise forms.ValidationError("Each rating category must appear exactly once.")
        categories_submitted = {
            form.cleaned_data["category"].pk
            for form in self.forms
            if form.cleaned_data.get("category")
        }
        required_categories = set(RatingCategory.objects.values_list("pk", flat=True))
        missing = required_categories - categories_submitted
        if missing:
            missing_labels = RatingCategory.objects.filter(pk__in=missing).values_list(
                "label", flat=True
            )
            raise forms.ValidationError(f"A score is required for: {', '.join(missing_labels)}.")


class IssueReportForm(forms.ModelForm):
    """Validates an issue report submission."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ("title", "description"):
            self.fields[field].validators.append(validate_public_text)

    class Meta:
        model = IssueReport
        fields = ["title", "category", "description"]
        help_texts = {
            "description": "Describe the building issue without exact apartment numbers or private personal information."
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "maxlength": 2000}),
        }
