from django.urls import include, path

urlpatterns = [
    path("api/", include("sala_llena.api.urls")),
]
