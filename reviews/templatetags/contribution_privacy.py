from django import template

from reviews.privacy import redact_unit_numbers

register = template.Library()
register.filter(redact_unit_numbers)
