from django.db import DatabaseError
from django.http import HttpResponse
from django.utils.deprecation import MiddlewareMixin


class DatabaseUnavailableMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        if isinstance(exception, DatabaseError):
            return HttpResponse(
                '<!doctype html><html lang="en"><meta name="viewport" content="width=device-width, initial-scale=1">'
                "<title>Service temporarily unavailable</title><main><h1>Service temporarily unavailable</h1>"
                "<p>We could not complete your request. Please try again shortly. "
                'Check your account before resubmitting content.</p><a href="/">Return to search</a></main></html>',
                status=503,
                headers={"Retry-After": "30"},
            )
