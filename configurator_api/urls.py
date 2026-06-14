from django.urls import path

from configurator_api import views

urlpatterns = [
    path("parameters/", views.parameters, name="parameters"),
    path("configure/", views.configure, name="configure"),
    path("optimise/", views.optimise, name="optimise"),
    path("jobs/<str:job_id>/", views.job_status, name="job_status"),
    path("jobs/<str:job_id>/cancel/", views.job_cancel, name="job_cancel"),
    path("results/", views.results, name="results"),
]
