from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path("terms/", TemplateView.as_view(template_name="policies/terms.html"), name="terms"),
    path(
        "guidelines/",
        TemplateView.as_view(template_name="policies/guidelines.html"),
        name="guidelines",
    ),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("moderation/", include("moderation.urls")),
    path("", include("reviews.urls")),
    path("", include("buildings.urls")),
]
