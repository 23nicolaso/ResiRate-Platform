import re
import unicodedata

from django.core.exceptions import ValidationError

UNIT_REFERENCE = re.compile(
    r"\b(?:apartment|apt\.?|unit|suite|flat)\s*(?:no\.?\s*|number\s*|#\s*)?"
    r"(?=[a-z0-9-]*\d)[a-z0-9]+(?:-[a-z0-9]+)*\b"
    r"|(?<!\w)#\s*\d+[a-z0-9-]*\b",
    re.IGNORECASE,
)


def redact_unit_numbers(text):
    normalized = unicodedata.normalize("NFKC", text)
    if not UNIT_REFERENCE.search(normalized):
        return text
    return UNIT_REFERENCE.sub("[unit omitted]", normalized)


def validate_public_text(value):
    if UNIT_REFERENCE.search(unicodedata.normalize("NFKC", value)):
        raise ValidationError("Remove the exact apartment or unit number before submitting.")
