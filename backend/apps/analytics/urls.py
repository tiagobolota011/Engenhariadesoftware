from django.urls import path

from apps.analytics import views

urlpatterns = [
    path("analytics/", views.DashboardView.as_view(), name="analytics"),
]
