from django.urls import path

from configurator_api import views

urlpatterns = [
    path("parameters/", views.parameters, name="parameters"),
    path("configure/", views.configure, name="configure"),
    path("optimise/", views.optimise, name="optimise"),
    path("results/", views.results, name="results"),
]
