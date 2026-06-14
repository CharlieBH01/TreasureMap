from django.urls import include, path

urlpatterns = [
    path("api/", include("configurator_api.urls")),
    path("", include("frontend.urls")),
]
