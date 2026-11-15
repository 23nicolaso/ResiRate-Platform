from django import forms

from .models import ContentReport


class ContentReportForm(forms.ModelForm):
    class Meta:
        model = ContentReport
        fields = ["reason", "comment"]
        widgets = {"comment": forms.Textarea(attrs={"rows": 3})}
        help_texts = {
            "comment": "Optional details for moderators only. Do not include private personal information."
        }


class ResolutionForm(forms.Form):
    decision = forms.ChoiceField(
        choices=[("dismissed", "Keep content and dismiss reports"), ("removed", "Remove content")]
    )
    note = forms.CharField(
        max_length=1000, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
